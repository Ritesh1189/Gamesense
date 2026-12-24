import pytest

from app.game_engine.algebrawl import (LEVEL_PLANS, MAX_VALUE, OPS, apply_op, evaluate, generate_level,
                                       outcome, solve_all)


# ---- single operations ---------------------------------------------------------------
@pytest.mark.parametrize("value,op,operand,expected", [
    (6, "add", 4, 10), (6, "sub", 4, 2), (6, "mul", 4, 24), (24, "div", 4, 6), (7, "sq", None, 49),
    (4, "sub", 4, 0), (0, "div", 5, 0),
])
def test_valid_operations(value, op, operand, expected):
    assert apply_op(value, op, operand) == (expected, None)


@pytest.mark.parametrize("value,op,operand,error", [
    (6, "div", 0, "div_zero"),          # never divide by zero
    (7, "div", 2, "not_exact"),         # no fractions
    (3, "sub", 5, "negative"),          # no negative numbers
    (MAX_VALUE, "add", 1, "too_large"),
    (400, "sq", None, "too_large"),     # 160,000 > 100,000
    (6, "add", None, "missing_operand"),
    (6, "pow", 2, "unknown_op"),
])
def test_invalid_operations_are_rejected_with_a_reason(value, op, operand, error):
    assert apply_op(value, op, operand) == (None, error)


# ---- whole chains --------------------------------------------------------------------
def test_example_from_the_spec_mouse_times_hedgehog():
    # Mouse = 6, Hedgehog = 4, enemy target = 24  ->  6 x 4 = 24
    res, err = evaluate([6, 4], 0, [{"op": "mul", "unit": 1}], OPS)
    assert (res, err) == (24, None) and outcome(res, 24) == "SUCCESS"


def test_multi_step_chain_is_left_to_right():
    assert evaluate([6, 4, 2], 0, [{"op": "mul", "unit": 1}, {"op": "sub", "unit": 2}], OPS) == (22, None)
    assert evaluate([5], 0, [{"op": "sq"}], OPS) == (25, None)
    assert evaluate([3, 2], 0, [{"op": "add", "unit": 1}, {"op": "sq"}], OPS) == (25, None)


@pytest.mark.parametrize("start,steps,error", [
    (0, [{"op": "add", "unit": 0}], "unit_reused"),                       # start unit reused as operand
    (0, [{"op": "add", "unit": 1}, {"op": "add", "unit": 1}], "unit_reused"),
    (9, [{"op": "add", "unit": 1}], "bad_unit"),
    (0, [{"op": "add", "unit": 9}], "bad_unit"),
    (0, [{"op": "add", "unit": True}], "bad_unit"),
    (0, [{"op": "add"}], "bad_unit"),
    (0, [], "empty"),
    ("x", [{"op": "add", "unit": 1}], "bad_unit"),
    (0, [{"op": "div", "unit": 1}], "not_exact"),                         # 6 / 4
    (0, "nope", "empty"),
    (0, [None], "op_not_allowed"),
])
def test_bad_chains_never_raise_and_report_why(start, steps, error):
    assert evaluate([6, 4], start, steps, OPS) == (None, error)


def test_operations_not_allowed_on_the_level_are_rejected():
    assert evaluate([6, 4], 0, [{"op": "mul", "unit": 1}], ("add", "sub")) == (None, "op_not_allowed")
    assert evaluate([6], 0, [{"op": "sq"}], ("add",)) == (None, "op_not_allowed")


def test_outcomes():
    assert outcome(24, 24) == "SUCCESS" and outcome(10, 24) == "UNDER" and outcome(30, 24) == "OVER"


# ---- solver --------------------------------------------------------------------------
def test_solver_is_exhaustive_and_finds_fewest_steps():
    reach = solve_all([6, 4, 3], ("add", "sub", "mul", "div"))
    assert reach[24]["steps"] == 1 and reach[24]["units"] == 2           # 6 x 4
    assert reach[72]["steps"] == 2 and reach[72]["units"] == 3           # 6 x 4 x 3
    assert reach[7]["steps"] == 1                                         # 4 + 3
    assert 1000 not in reach


def test_solver_prefers_fewer_units_on_ties():
    reach = solve_all([2, 3, 6], ("add", "mul"))
    assert reach[12]["steps"] == 1                                        # 2 x 6, not (2+... )
    assert reach[12]["units"] == 2


def test_every_solver_chain_evaluates_to_its_value():
    values, ops = [5, 3, 7, 2], OPS
    for target, info in solve_all(values, ops).items():
        res, err = evaluate(values, info["start"], info["chain"], ops)
        assert err is None and res == target and len(info["chain"]) == info["steps"]


def test_squaring_only_available_when_allowed():
    assert 25 in solve_all([5], OPS) and 25 not in solve_all([5], ("add", "mul"))


# ---- generated levels ----------------------------------------------------------------
def test_nine_levels_three_per_difficulty_with_bosses_on_every_third():
    assert [p[0] for p in LEVEL_PLANS] == ["EASY"] * 3 + ["MEDIUM"] * 3 + ["HARD"] * 3
    bosses = [any(w["boss"] for w in generate_level(n)["waves"]) for n in range(1, 10)]
    assert bosses == [False, False, True] * 3


def test_operations_unlock_with_difficulty():
    assert set(generate_level(1)["allowed_ops"]) == {"add", "sub", "mul"}
    assert "div" in generate_level(4)["allowed_ops"] and "sq" not in generate_level(4)["allowed_ops"]
    assert set(generate_level(7)["allowed_ops"]) == set(OPS)


@pytest.mark.parametrize("n", range(1, 10))
def test_every_generated_phase_is_solvable_with_exactly_the_stated_optimum(n):
    level = generate_level(n)
    assert level["king_hp"] == 3
    total = 0
    for wave in level["waves"]:
        for ph in wave["phases"]:
            values = [u["value"] for u in ph["squad"]]
            assert ph["squad"][0]["kind"] == "KING" and all(v >= 2 for v in values)
            assert ph["target"] not in values and 2 <= ph["target"] <= 999
            chain = ph["optimal_chain"]
            res, err = evaluate(values, chain["start"], chain["steps"], level["allowed_ops"])
            assert err is None and res == ph["target"]
            assert len(chain["steps"]) == ph["optimal_steps"]
            # nothing shorter exists (solver is exhaustive)
            assert solve_all(values, level["allowed_ops"])[ph["target"]]["steps"] == ph["optimal_steps"]
            total += ph["optimal_steps"]
    assert level["optimal_steps_total"] == total


def test_generation_is_deterministic():
    assert generate_level(5) == generate_level(5)
    assert generate_level(5) != generate_level(6)
