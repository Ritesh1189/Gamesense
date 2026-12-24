import pytest

from app.game_engine.tube_sorter import (apply_pour, generate_level, is_solved, pour_amount,
                                         solve, top_run)


def test_top_run():
    assert top_run([]) == (None, 0)
    assert top_run([1, 2, 2, 2]) == (2, 3)


def test_pour_into_empty_and_same_colour():
    tubes = [[0, 1, 1], [], [1]]
    assert pour_amount(tubes, 0, 1) == 2          # whole run into empty tube
    assert pour_amount(tubes, 0, 2) == 2          # same top colour
    new, n = apply_pour(tubes, 0, 1)
    assert new == [[0], [1, 1], [1]] and n == 2
    assert tubes == [[0, 1, 1], [], [1]]          # input is not mutated


def test_pour_rejects_wrong_colour_empty_source_same_tube_and_bad_index():
    tubes = [[0, 1], [0], []]
    assert pour_amount(tubes, 0, 1) == 0          # top 1 onto 0
    assert pour_amount(tubes, 2, 0) == 0          # empty source
    assert pour_amount(tubes, 0, 0) == 0
    assert pour_amount(tubes, 0, 9) == 0
    with pytest.raises(ValueError):
        apply_pour(tubes, 0, 1)


def test_capacity_limits_amount_and_blocks_full_tube():
    tubes = [[2, 2, 2], [2, 2, 2, 0][:3] + [], [2, 2, 2, 2]]
    assert pour_amount([[3, 2, 2, 2], [2, 2]], 0, 1) == 2   # 3 units on top, only room for 2
    assert pour_amount(tubes, 0, 2) == 0                     # destination full
    assert pour_amount([[2, 2, 2], [2]], 0, 1) == 3          # fits exactly


def test_solved_criterion():
    assert is_solved([[1, 1], [2, 2, 2], []])
    assert not is_solved([[1, 2], []])


def test_solver_finds_shortest_path():
    tubes = [[0, 1], [1, 0], []]
    res = solve(tubes)
    assert res["exact"] and res["solvable"]
    state = tubes
    for s, d in res["moves"]:
        state, _ = apply_pour(state, s, d)
    assert is_solved(state)
    assert len(res["moves"]) == 2   # loose rule: [0],[1,1],[0] is already solved


def test_solver_detects_unsolvable():
    # No empty tube and every tube capped by a different colour: no legal move at all.
    res = solve([[0, 1], [1, 0]])
    assert res["solvable"] is False and res["exact"] is True


def test_solver_reports_budget_exhaustion_honestly():
    tubes, _ = generate_level(6, 2, seed=5)
    res = solve(tubes, node_cap=10)
    assert res["moves"] is None and res["exact"] is False and res["solvable"] is None


def test_generated_levels_are_deterministic_and_solvable():
    a = generate_level(4, 2, seed=42)
    b = generate_level(4, 2, seed=42)
    assert a == b
    tubes, optimal = a
    assert len(tubes) == 6 and not is_solved(tubes)
    assert len(solve(tubes)["moves"]) == optimal
    # each colour appears exactly capacity times
    flat = [c for t in tubes for c in t]
    assert all(flat.count(c) == 4 for c in range(4))
