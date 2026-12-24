"""Extractor tests drive simulated players, so each expected value is known in advance."""
from datetime import datetime, timedelta, timezone

from app.analytics.algebrawl_params import PARAMETER_KEYS, extract
from app.game_engine.algebrawl import OPS, generate_level

T0 = datetime(2026, 12, 9, 10, 0, tzinfo=timezone.utc)
ACT = "LEVEL-01"


def real_levels(nums=(1, 2, 3)):
    return {f"LEVEL-{n:02d}": generate_level(n) for n in nums}


def hand_level(squad=(6, 4, 3), target=24, opt_steps=1, opt_units=2, difficulty="EASY"):
    """One battle: squad 6/4/3, target 24 (6 x 4)."""
    ph = {"squad": [{"kind": "KING", "value": v} if i == 0 else {"kind": "MOUSE", "value": v} for i, v in enumerate(squad)],
          "target": target, "optimal_steps": opt_steps, "optimal_units": opt_units}
    return {ACT: {"difficulty": difficulty, "allowed_ops": list(OPS), "king_hp": 3, "optimal_steps_total": opt_steps,
                  "waves": [{"boss": False, "phases": [ph]}]}}


class Player:
    def __init__(self):
        self.events, self.t = [], T0

    def add(self, etype, act=ACT, rt=None, gap=0.5, **md):
        self.t += timedelta(seconds=gap if rt is None else rt)
        self.events.append({"event_type": etype, "activity_id": act, "response_time": rt, "timestamp": self.t, "metadata": md})

    def start(self, act=ACT):
        self.add("LEVEL_START", act)

    def battle(self, w=0, p=0, act=ACT):
        self.add("BATTLE_START", act, wave=w, phase=p)

    def build(self, start, steps, rt=2.0, act=ACT):
        self.add("START_UNIT", act, unit=start)
        for s in steps:
            self.add("EQUATION_STEP", act, rt=rt, op=s["op"], unit=s.get("unit"))

    def attack(self, start, steps, calc=5.0, w=0, p=0, act=ACT):
        self.add("ATTACK", act, rt=1.0, wave=w, phase=p, start=start, steps=steps, calc_time_s=calc)

    def play_chain(self, start, steps, calc=5.0, rt=2.0, w=0, p=0, act=ACT):
        self.build(start, steps, rt, act)
        self.attack(start, steps, calc, w, p, act)

    def play_level_optimally(self, levels, act, rt=2.0, duration=60):
        self.start(act)
        for w, wave in enumerate(levels[act]["waves"]):
            for p, ph in enumerate(wave["phases"]):
                c = ph["optimal_chain"]
                self.battle(w, p, act)
                self.play_chain(c["start"], c["steps"], rt=rt, w=w, p=p, act=act)
        self.add("LEVEL_COMPLETE", act, duration_s=duration)


MUL = [{"op": "mul", "unit": 1}]


def test_no_events_gives_no_data():
    P, summaries, meta = extract(hand_level(), [])
    assert list(P) == PARAMETER_KEYS and len(PARAMETER_KEYS) == 20
    assert all(v is None for v in P.values()) and summaries == [] and meta["tamper_events"] == 0


def test_optimal_play_of_a_real_level():
    levels, p = real_levels(), Player()
    p.play_level_optimally(levels, "LEVEL-02", duration=45)         # depths 1 and 2
    P, summaries, meta = extract(levels, p.events)
    assert meta["tamper_events"] == 0 and summaries[0]["completed"]
    assert P["operation_efficiency"] == 100 and P["unit_resource_management"] == 100
    assert P["total_operations"] == 3 and P["optimal_equation_path"] == 3
    assert P["multi_step_depth"] == 2 and P["strategic_planning_horizon"] == 1.5   # mean of clean wins 1 and 2
    assert P["level_completion_time"] == 45
    assert P["target_mismatch_rate"] is None                       # fewer than 3 attacks
    assert P["constraint_violations"] == 0 and P["undo_count"] == 0
    assert P["session_persistence"] is None                        # a single attempt is not evidence


def test_failed_attacks_mismatch_adaptation_and_recovery():
    levels, p = hand_level(), Player()
    p.start(); p.battle()
    p.play_chain(0, [{"op": "add", "unit": 1}], calc=5)                          # 6+4=10  UNDER
    p.play_chain(0, [{"op": "mul", "unit": 1}, {"op": "mul", "unit": 2}], calc=6)  # 72     OVER
    p.play_chain(1, [{"op": "mul", "unit": 2}], calc=7)                          # 12     UNDER
    p.play_chain(0, MUL, calc=8)                                                 # 24     SUCCESS
    P, _, meta = extract(levels, p.events)
    assert meta["tamper_events"] == 0
    assert P["target_mismatch_rate"] == 75.0
    assert P["adaptive_strategy"] == 100.0                                       # never repeated a failed equation
    assert P["avg_calculation_time"] == 6.5
    assert round(P["error_recovery_time"], 2) == round((21 + 15 + 8) / 3, 2)
    assert P["operation_efficiency"] == 100 and P["strategic_planning_horizon"] == 1


def test_repeating_a_failed_equation_is_not_adaptive():
    levels, p = hand_level(), Player()
    p.start(); p.battle()
    for _ in range(3):
        p.play_chain(0, [{"op": "add", "unit": 1}])                              # same wrong equation x3
    p.play_chain(0, MUL)
    # transitions after a failure: wrong->wrong, wrong->wrong, wrong->right; only the last one changed approach
    assert round(extract(levels, p.events)[0]["adaptive_strategy"], 2) == 33.33


def test_inefficient_winning_equation_lowers_efficiency_and_unit_management():
    # target 24 reached the long way: 6 + 4 = 10, + 3 = 13 is not 24; use 4 x 3 x ... : 6 x 4 x 3 = 72 != 24.
    # Use squad 6,4,3,2 with target 24: (6 x 3) + ... -> 6 x 4 = 24 is optimal (1 step, 2 units);
    # the student plays 6 x 2 = 12, x 4 = 48, / 2... instead play 3 x 4 = 12 then x 2 = 24 (2 steps, 3 units).
    levels = hand_level(squad=(6, 4, 3, 2))
    p = Player()
    p.start(); p.battle()
    p.play_chain(2, [{"op": "mul", "unit": 1}, {"op": "mul", "unit": 3}])
    P, _, _ = extract(levels, p.events)
    assert P["operation_efficiency"] == 50.0                                     # 1 optimal / 2 used
    assert P["multi_step_depth"] == 2
    p2 = Player()
    p2.start(); p2.battle()
    p2.play_chain(2, [{"op": "mul", "unit": 1}, {"op": "mul", "unit": 3}])
    p2.battle()
    p2.play_chain(2, [{"op": "mul", "unit": 1}, {"op": "mul", "unit": 3}])
    assert round(extract(levels, p2.events)[0]["unit_resource_management"], 2) == round(2 / 3 * 100, 2)


def test_undo_replays_partial_equation_for_strategic_and_immediate_undos():
    levels, p = hand_level(), Player()
    p.start(); p.battle()
    for _ in range(5):
        p.add("START_UNIT", unit=0)
        p.add("EQUATION_STEP", rt=2.0, op="mul", unit=1)       # 24
        p.add("EQUATION_STEP", rt=2.0, op="mul", unit=2)       # 72 (> target)
        p.add("UNDO")                                           # undoes 72: strategic (overshoot)
        p.add("UNDO")                                           # undoes 24: not > target
        p.add("UNDO")                                           # takes back the start unit
    P, _, meta = extract(levels, p.events)
    assert meta["tamper_events"] == 0
    assert P["undo_count"] == 15
    assert round(P["strategic_undo_ratio"], 2) == 33.33
    assert P["immediate_backtracking"] == 100.0                 # all within 2s of what they removed
    assert P["nonlinear_math_preference"] == 100.0              # ten multiplications


def test_slow_undo_is_not_immediate():
    levels, p = hand_level(), Player()
    p.start(); p.battle()
    for _ in range(5):
        p.add("START_UNIT", unit=0)
        p.add("EQUATION_STEP", rt=2.0, op="add", unit=1)
        p.add("UNDO", gap=10)                                   # 10s later
        p.add("UNDO", gap=10)
    P, _, _ = extract(levels, p.events)
    assert P["immediate_backtracking"] == 0.0
    assert P["nonlinear_math_preference"] == 0.0 if P["nonlinear_math_preference"] is not None else True


def test_constraint_violations_counted():
    levels, p = hand_level(), Player()
    p.start(); p.battle()
    for reason in ("div_zero", "not_exact", "unit_reused"):
        p.add("INVALID_STEP", reason=reason)
    P, _, _ = extract(levels, p.events)
    assert P["constraint_violations"] == 3


def test_tampering_is_ignored_not_trusted():
    levels, p = hand_level(), Player()
    p.start(); p.battle()
    p.attack(0, [{"op": "add", "unit": 0}])                      # unit reused
    p.attack(0, [{"op": "div", "unit": 1}])                      # 6/4 not exact
    p.attack(7, MUL)                                              # no such unit
    p.add("EQUATION_STEP", op="mul", unit=1)                      # step before any START_UNIT
    p.add("UNDO")                                                 # nothing to undo
    p.add("BATTLE_START", wave=5, phase=5)                        # no such battle
    p.add("LEVEL_COMPLETE", duration_s=1)                         # nothing was won
    P, summaries, meta = extract(levels, p.events)
    assert meta["tamper_events"] == 7
    assert P["total_operations"] is None
    assert [(x["activity_id"], x["completed"]) for x in summaries] == [(ACT, False)]   # attempt exists, never completed


def test_forged_probe_or_unknown_kind_is_tampering():
    levels, p = hand_level(), Player()
    p.add("MEMORY_PROBE", kind="hack", wave=0, phase=0, chosen=24)
    p.add("MEMORY_PROBE", kind="target", wave=9, phase=0, chosen=24)
    p.add("MEMORY_PROBE", kind="target", wave=0, phase=0, chosen="24")
    assert extract(levels, p.events)[2]["tamper_events"] == 3


def test_working_memory_scored_from_the_stored_level():
    levels, p = hand_level(), Player()
    p.add("MEMORY_PROBE", kind="target", wave=0, phase=0, chosen=24)        # right
    p.add("MEMORY_PROBE", kind="king_value", wave=0, phase=0, chosen=6)     # right
    p.add("MEMORY_PROBE", kind="target", wave=0, phase=0, chosen=25)        # wrong
    assert round(extract(levels, p.events)[0]["numerical_working_memory"], 2) == 66.67
    q = Player()
    q.add("MEMORY_PROBE", kind="target", wave=0, phase=0, chosen=24)
    assert extract(levels, q.events)[0]["numerical_working_memory"] is None


def test_restart_lowers_persistence_and_incomplete_level_is_not_completed():
    levels, p = real_levels(), Player()
    p.start("LEVEL-01")
    p.battle(0, 0, "LEVEL-01")
    p.add("RESTART", "LEVEL-01")
    p.play_level_optimally(levels, "LEVEL-01")
    P, summaries, meta = extract(levels, p.events)
    assert [s["completed"] for s in summaries] == [False, True]
    assert P["session_persistence"] == 50 and meta["restarts"] == 1


def test_arithmetic_response_time_ignores_squaring_and_pauses():
    levels, p = hand_level(), Player()
    p.start(); p.battle()
    # ten basic steps in ten separate chains; the first "took" 15 minutes (tab left open)
    for i in range(10):
        p.add("START_UNIT", unit=0)
        p.add("EQUATION_STEP", rt=900.0 if i == 0 else 3.0, op="add", unit=1)
    P, _, _ = extract(levels, p.events)
    assert P["arithmetic_response_time"] is None                # only 9 usable timings (900s excluded): not enough
    for _ in range(2):
        p.add("START_UNIT", unit=0)
        p.add("EQUATION_STEP", rt=3.0, op="add", unit=1)
    assert extract(levels, p.events)[0]["arithmetic_response_time"] == 3.0


def test_fatigue_compares_same_difficulty_first_vs_last():
    levels, p = real_levels((4, 5, 6)), Player()
    for n, rt in zip((4, 5, 6), (2.0, 3.0, 4.0)):
        p.play_level_optimally(levels, f"LEVEL-{n:02d}", rt=rt)
    assert extract(levels, p.events)[0]["cognitive_fatigue"] == 100.0       # 2s -> 4s per step
