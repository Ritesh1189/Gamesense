import pytest

from app.career_matching.matcher import match_professions
from app.scoring import normalize as N
from app.scoring.engine import compute_skills, hint_factor, normalise_parameters

G = "TEST_TUBE_COLOR_SORTER"


# ---- normalisation helpers -----------------------------------------------------------
def test_none_never_becomes_a_number():
    assert N.higher_is_better(None, 0, 10) is None
    assert N.lower_is_better(None, 0, 10) is None
    assert N.ratio_pct(None) is None
    assert N.band(None, 0, 1, 2, 3) is None
    assert N.rate(None, 5) is None and N.rate(3, 0) is None


def test_linear_helpers_and_clamping():
    assert N.higher_is_better(5, 0, 10) == 50
    assert N.higher_is_better(99, 0, 10) == 100 and N.higher_is_better(-5, 0, 10) == 0
    assert N.lower_is_better(0, 0, 10) == 100 and N.lower_is_better(10, 0, 10) == 0
    assert N.lower_is_better(2.5, 0, 10) == 75
    assert N.ratio_pct(140) == 100 and N.ratio_pct(-3) == 0


def test_band_penalises_both_too_fast_and_too_slow():
    f = lambda x: N.band(x, 0.3, 2, 10, 40)
    assert f(5) == 100 and f(2) == 100 and f(10) == 100          # inside the band
    assert f(0.3) == 0 and f(40) == 0 and f(100) == 0            # impulsive / far too slow
    assert 0 < f(1) < 100 and 0 < f(25) < 100
    assert f(1) < f(2) and f(25) > f(40)                          # faster is NOT always better


# ---- parameter normalisation ---------------------------------------------------------
RAW = {"step_efficiency": 100.0, "total_moves": 20.0, "optimal_moves": 20.0, "invalid_move_attempts": 0.0,
       "redundant_moves": 0.0, "move_reversal": 0.0, "planning_horizon": 10.0, "persistence": 100.0,
       "undo_count": 2.0, "level_completion_time": 40.0}


def test_nothing_scored_when_no_level_completed():
    out = normalise_parameters(G, RAW, completed=0, max_difficulty=None)
    assert all(p["normalized"] is None for p in out.values())
    assert out["step_efficiency"]["status"] == "not_enough_data"


def test_easy_only_play_is_capped_but_hard_is_not():
    easy = normalise_parameters(G, RAW, completed=2, max_difficulty="EASY")
    med = normalise_parameters(G, RAW, completed=2, max_difficulty="MEDIUM")
    hard = normalise_parameters(G, RAW, completed=2, max_difficulty="HARD")
    assert easy["step_efficiency"]["normalized"] == 70
    assert med["step_efficiency"]["normalized"] == 85
    assert hard["step_efficiency"]["normalized"] == 100
    assert easy["invalid_move_attempts"]["normalized"] == 70     # perfect, but capped


def test_informational_parameters_are_shown_not_scored():
    out = normalise_parameters(G, RAW, completed=2, max_difficulty="HARD")
    assert out["undo_count"]["status"] == "informational" and out["undo_count"]["normalized"] is None
    assert out["total_moves"]["status"] == "informational"


def test_rate_based_parameters_use_per_move_rates_not_raw_counts():
    raw = dict(RAW, redundant_moves=3.0, total_moves=30.0)       # 10% of moves
    out = normalise_parameters(G, raw, completed=2, max_difficulty="HARD")
    assert round(out["redundant_moves"]["normalized"], 1) == 66.7  # 1 - 0.10/0.30
    more = dict(raw, redundant_moves=3.0, total_moves=300.0)     # same count over far more moves
    assert normalise_parameters(G, more, 2, "HARD")["redundant_moves"]["normalized"] > 95


def test_difficulty_dependent_planning_uses_level_length():
    # same streak of 5 clean moves: more impressive on 10-move levels than on 5-move levels
    short = normalise_parameters(G, dict(RAW, planning_horizon=5.0, optimal_moves=10.0), 2, "HARD")  # 5 per level
    long_ = normalise_parameters(G, dict(RAW, planning_horizon=5.0, optimal_moves=40.0), 2, "HARD")  # 20 per level
    assert short["planning_horizon"]["normalized"] == 100
    assert long_["planning_horizon"]["normalized"] == 25


def test_missing_raw_value_is_not_enough_data():
    out = normalise_parameters(G, {"step_efficiency": None}, 2, "HARD")
    assert out["working_memory"]["status"] == "not_enough_data" and out["working_memory"]["normalized"] is None


# ---- skills --------------------------------------------------------------------------
def test_skill_is_weighted_average_of_available_parameters():
    s = compute_skills({"G.a": 80, "G.b": 40}, {"x": {"G.a": 3, "G.b": 1}})
    assert s["x"]["score"] == 70.0 and s["x"]["evidence_count"] == 2 and s["x"]["coverage"] == 100


def test_skill_needs_half_of_its_weight_backed_by_data():
    weights = {"x": {"G.a": 1, "G.b": 1, "G.c": 2}}
    assert compute_skills({"G.c": 90}, weights)["x"]["score"] == 90.0   # exactly 50% coverage: ok
    low = compute_skills({"G.a": 90}, weights)["x"]
    assert low["score"] is None and low["coverage"] == 25               # 25%: "Not enough data"
    assert compute_skills({}, weights)["x"]["score"] is None
    assert compute_skills({"G.a": 1}, {"y": {}})["y"]["score"] is None  # no weights at all


def test_hint_penalty_applies_only_to_reasoning_skills():
    params = {"G.a": 80}
    weights = {"planning": {"G.a": 1}, "memory": {"G.a": 1}}
    s = compute_skills(params, weights, hint_mult=0.5)
    assert s["planning"]["score"] == 40.0 and s["memory"]["score"] == 80.0


def test_hint_factor_values():
    assert hint_factor(0, 3) == 1.0
    assert hint_factor(2, 2) == pytest.approx(0.85)
    assert hint_factor(50, 2) == 0.4          # floored
    assert hint_factor(5, 0) == 1.0           # nothing completed: no division by zero


# ---- profession matching -------------------------------------------------------------
PROFS = [
    {"name": "A", "field": "f", "weights": {"s1": 3, "s2": 1}},
    {"name": "B", "field": "f", "weights": {"s1": 1, "s3": 1, "s4": 2}},
    {"name": "C", "field": "f", "weights": {"s2": 1}},
]
STREAMS = {"s1": "SCIENCE", "s2": "SCIENCE", "s3": "COMMERCE", "s4": "ARTS"}


def test_match_is_the_documented_weighted_average():
    m = match_professions({"s1": 80, "s2": 40, "s3": None, "s4": None}, PROFS, STREAMS)
    a = next(x for x in m if x["profession"] == "A")
    assert a["match_score"] == 70.0                      # (3*80 + 1*40) / 4
    assert [c["skill"] for c in a["contributing_skills"]] == ["s1", "s2"]
    assert a["strengths"] == ["s1"] and a["evidence_coverage"] == 100


def test_profession_needs_half_its_weight_measured():
    m = match_professions({"s1": 80, "s2": None, "s3": None, "s4": None}, PROFS, STREAMS)
    names = [x["profession"] for x in m]
    assert "B" not in names                               # only 25% of B's weight is measured
    assert "C" not in names                               # nothing measured


def test_explanation_lists_unmeasured_skills_to_explore():
    m = match_professions({"s1": 90, "s2": None, "s3": 50, "s4": None}, PROFS, STREAMS)
    b = next(x for x in m if x["profession"] == "B")     # coverage 2/4 = 50%: allowed
    assert b["match_score"] == 70.0 and b["evidence_coverage"] == 50
    assert b["to_explore"] == [{"skill": "s4", "how": "Play the Arts game to add evidence"}]


def test_results_sorted_and_limited():
    profs = [{"name": f"P{i}", "field": "f", "weights": {"s1": 1}} for i in range(8)]
    scores = {"s1": 60}
    assert len(match_professions(scores, profs, STREAMS)) == 5
    assert len(match_professions(scores, profs, STREAMS, limit=3)) == 3
    ranked = match_professions({"s1": 50, "s2": 90}, PROFS, STREAMS)
    assert [r["match_score"] for r in ranked] == sorted((r["match_score"] for r in ranked), reverse=True)
