"""Extractor tests use simulated players, so expected values are known in advance."""
from datetime import datetime, timedelta, timezone

from app.analytics.tube_params import PARAMETER_KEYS, extract
from app.game_engine.tube_sorter import apply_pour, generate_level, solve

T0 = datetime(2026, 12, 9, 10, 0, tzinfo=timezone.utc)


def make_levels(n=3, diff="EASY"):
    levels = {}
    for i in range(1, n + 1):
        tubes, opt = generate_level(3, 2, seed=i)
        levels[f"LEVEL-{i:02d}"] = {"tubes": tubes, "capacity": 4, "optimal_moves": opt, "difficulty": diff}
    return levels


class Player:
    """Builds an ordered event log the way the real client would."""

    def __init__(self):
        self.events, self.t = [], T0

    def add(self, etype, act, rt=None, **md):
        self.t += timedelta(seconds=rt or 0.5)
        self.events.append({"event_type": etype, "activity_id": act, "response_time": rt,
                            "timestamp": self.t, "metadata": md})

    def start(self, act):
        self.add("LEVEL_START", act)

    def pour(self, act, s, d, rt=2.0):
        self.add("POUR", act, rt, source=s, destination=d)

    def solve_level(self, levels, act, rt=2.0, duration=30):
        self.start(act)
        for s, d in solve(levels[act]["tubes"])["moves"]:
            self.pour(act, s, d, rt)
        self.add("LEVEL_COMPLETE", act, duration_s=duration)


def test_no_events_gives_no_data_never_invented_numbers():
    P, summaries, _ = extract(make_levels(), [])
    assert set(P) == set(PARAMETER_KEYS) and len(PARAMETER_KEYS) == 20
    assert all(v is None for v in P.values()) and summaries == []


def test_perfect_play_has_full_efficiency_and_exact_move_counts():
    levels, p = make_levels(), Player()
    p.solve_level(levels, "LEVEL-01")
    P, _, meta = extract(levels, p.events)
    opt = levels["LEVEL-01"]["optimal_moves"]
    assert P["step_efficiency"] == 100
    assert P["total_moves"] == opt == P["optimal_moves"]
    assert P["invalid_move_attempts"] == 0 and P["undo_count"] == 0
    assert P["level_completion_time"] == 30
    assert meta["tamper_events"] == 0
    # single level: not enough evidence for comparisons
    assert P["first_move_time"] is None and P["persistence"] is None and P["cognitive_fatigue"] is None


def test_inefficient_play_lowers_step_efficiency():
    # Hand-built board whose shortest solution is 2 pours; the student needs 3.
    levels = {"LEVEL-01": {"tubes": [[0, 1], [1, 0], []], "capacity": 4, "optimal_moves": 2, "difficulty": "EASY"}}
    p = Player()
    p.start("LEVEL-01")
    for s_, d in [(1, 2), (0, 1), (2, 0)]:
        p.pour("LEVEL-01", s_, d)
    p.add("LEVEL_COMPLETE", "LEVEL-01", duration_s=40)
    P, _, meta = extract(levels, p.events)
    assert meta["tamper_events"] == 0
    assert P["total_moves"] == 3 and round(P["step_efficiency"], 2) == 66.67


def test_undo_restores_state_and_is_counted_separately_from_reversal():
    levels, p = make_levels(), Player()
    act = "LEVEL-01"
    tubes = levels[act]["tubes"]
    empty = next(i for i, t in enumerate(tubes) if not t)
    src = next(i for i, t in enumerate(tubes) if t)
    p.start(act)
    p.pour(act, src, empty)
    p.add("UNDO", act)
    for s, d in solve(tubes)["moves"]:       # solution is valid only if undo really restored the board
        p.pour(act, s, d)
    p.add("LEVEL_COMPLETE", act, duration_s=20)
    P, summaries, meta = extract(levels, p.events)
    assert P["undo_count"] == 1
    assert summaries[0]["completed"] and meta["tamper_events"] == 0
    assert P["total_moves"] == levels[act]["optimal_moves"]   # undone pour is not counted


def test_reversal_and_redundant_moves_detected():
    # A=[1] and B=[1,1]: pouring A->B then B->A (all 3 units onto empty A) is legal, so a
    # student can shuttle back and forth. 10 alternating pours = 9 reversals, 9 revisited boards.
    levels = {"LEVEL-01": {"tubes": [[1], [1, 1], [], [0, 1, 0]], "capacity": 4, "optimal_moves": 3,
                           "difficulty": "EASY"}}
    p = Player()
    p.start("LEVEL-01")
    for i in range(10):
        p.pour("LEVEL-01", *((0, 1) if i % 2 == 0 else (1, 0)))
    P, _, meta = extract(levels, p.events)
    assert meta["tamper_events"] == 0
    assert P["move_reversal"] == 9 and P["redundant_moves"] == 9
    assert P["helper_tube_usage"] == 90.0   # all but the first pour land in a just-emptied tube


def test_illegal_pour_and_fake_completion_are_ignored_not_trusted():
    levels, p = make_levels(), Player()
    act = "LEVEL-01"
    p.start(act)
    p.pour(act, 0, 0)                           # illegal: same tube
    p.add("LEVEL_COMPLETE", act, duration_s=1)  # board is not solved
    P, summaries, meta = extract(levels, p.events)
    assert meta["tamper_events"] == 2
    assert P["total_moves"] is None and P["step_efficiency"] is None
    assert summaries[0]["completed"] is False


def test_working_memory_scored_server_side_from_level_config():
    levels, p = make_levels(), Player()
    act = "LEVEL-01"
    right = levels[act]["tubes"][0][0]
    wrong = (right + 1) % 3
    for chosen in (right, right, wrong):
        p.add("MEMORY_PROBE", act, tube=0, chosen_colour=chosen)
    P, _, _ = extract(levels, p.events)
    assert round(P["working_memory"], 2) == 66.67
    # fewer than 3 probes -> not enough data
    q = Player()
    q.add("MEMORY_PROBE", act, tube=0, chosen_colour=right)
    assert extract(levels, q.events)[0]["working_memory"] is None


def test_pauses_over_limit_are_excluded_from_timing():
    levels, p = make_levels(), Player()
    act = "LEVEL-01"
    p.start(act)
    moves = solve(levels[act]["tubes"])["moves"]
    for i, (s, d) in enumerate(moves):
        p.pour(act, s, d, rt=900.0 if i == 0 else 2.0)   # first move "took" 15 minutes (tab left open)
    p.add("LEVEL_COMPLETE", act, duration_s=30)
    assert extract(levels, p.events)[0]["first_move_time"] is None  # excluded, and <2 attempts anyway


def test_multi_level_parameters_and_fatigue_compares_same_difficulty():
    levels, p = make_levels(3), Player()
    for n, rt in enumerate((2.0, 3.0, 4.0), start=1):    # slower and slower on same-difficulty levels
        p.solve_level(levels, f"LEVEL-{n:02d}", rt=rt, duration=20 + n)
    P, _, _ = extract(levels, p.events)
    assert P["persistence"] == 100
    assert P["first_move_time"] == 3.0
    assert P["cognitive_fatigue"] == 100.0               # 2.0s -> 4.0s = +100%
    assert P["avg_decision_time"] is not None


def test_restart_counts_as_abandoned_attempt_lowering_persistence():
    levels, p = make_levels(), Player()
    act = "LEVEL-01"
    p.start(act)
    p.pour(act, *solve(levels[act]["tubes"])["moves"][0])
    p.add("RESTART", act)
    p.solve_level(levels, act)
    P, summaries, meta = extract(levels, p.events)
    assert [s["completed"] for s in summaries] == [False, True]
    assert P["persistence"] == 50 and meta["restarts"] == 1


def test_invalid_moves_and_error_adaptation():
    levels, p = make_levels(), Player()
    act = "LEVEL-01"
    p.start(act)
    for pair in [(0, 1), (0, 1), (0, 2), (1, 2)]:       # one exact repeat
        p.add("INVALID_MOVE", act, 1.5, source=pair[0], destination=pair[1])
    P, _, _ = extract(levels, p.events)
    assert P["invalid_move_attempts"] == 4
    assert P["error_adaptation"] == 75.0
