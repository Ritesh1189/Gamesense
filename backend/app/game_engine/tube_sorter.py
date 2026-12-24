"""Test Tube Color Sorter: pure game rules, reference solver and level generator.

No Flask/DB imports here, so the rules can be tested alone and reused by the analytics
extractor to replay a student's moves.

Rules (from the spec):
* Pour the top run of one colour from a source tube onto an empty tube or a tube whose top
  colour matches, as many units as fit in the destination.
* Solved when every non-empty tube holds a single colour.
"""
import random
from collections import deque

CAPACITY = 4


def top_run(tube):
    """(colour, run length) of the top of a tube, or (None, 0) if empty."""
    if not tube:
        return None, 0
    colour, n = tube[-1], 1
    while n < len(tube) and tube[-1 - n] == colour:
        n += 1
    return colour, n


def pour_amount(tubes, src, dst, cap=CAPACITY):
    """Units that would move from src to dst; 0 means the move is illegal."""
    if src == dst or not (0 <= src < len(tubes)) or not (0 <= dst < len(tubes)):
        return 0
    colour, run = top_run(tubes[src])
    if colour is None:
        return 0
    room = cap - len(tubes[dst])
    if room <= 0:
        return 0
    if tubes[dst] and tubes[dst][-1] != colour:
        return 0
    return min(run, room)


def apply_pour(tubes, src, dst, cap=CAPACITY):
    """Return (new_tubes, amount). Raises ValueError for an illegal move."""
    n = pour_amount(tubes, src, dst, cap)
    if n == 0:
        raise ValueError("illegal pour")
    new = [list(t) for t in tubes]
    moved = [new[src].pop() for _ in range(n)]
    new[dst].extend(moved)
    return new, n


def is_solved(tubes):
    return all(len(set(t)) <= 1 for t in tubes)


def canon(tubes):
    """Order-independent key: tubes are interchangeable for solving purposes."""
    return tuple(sorted(tuple(t) for t in tubes))


def legal_moves(tubes, cap=CAPACITY):
    out = []
    for i, t in enumerate(tubes):
        if not t:
            continue
        uniform = len(set(t)) == 1
        for j, d in enumerate(tubes):
            if pour_amount(tubes, i, j, cap) == 0:
                continue
            if uniform and not d:
                continue  # moving a pure tube into an empty one never helps the solver
            out.append((i, j))
    return out


def solve(tubes, cap=CAPACITY, node_cap=400_000):
    """Breadth-first reference solver -> shortest solution.

    Returns {"moves": [(src, dst)...] | None, "exact": bool, "solvable": bool|None}.
    exact=True means the move list is provably optimal (or the state is provably unsolvable).
    If the node budget runs out, moves=None, exact=False, solvable=None.
    """
    start = [list(t) for t in tubes]
    if is_solved(start):
        return {"moves": [], "exact": True, "solvable": True}
    seen = {canon(start)}
    queue = deque([(start, [])])
    while queue:
        state, path = queue.popleft()
        for i, j in legal_moves(state, cap):
            nxt, _ = apply_pour(state, i, j, cap)
            key = canon(nxt)
            if key in seen:
                continue
            if is_solved(nxt):
                return {"moves": path + [(i, j)], "exact": True, "solvable": True}
            seen.add(key)
            if len(seen) > node_cap:
                return {"moves": None, "exact": False, "solvable": None}
            queue.append((nxt, path + [(i, j)]))
    return {"moves": None, "exact": True, "solvable": False}


def generate_level(n_colours, n_empty, seed, cap=CAPACITY, min_optimal=3):
    """Deterministic, guaranteed-solvable level. Retries seeds until the solver proves it
    solvable with at least `min_optimal` moves. Returns (tubes, optimal_moves)."""
    rng = random.Random(seed)
    while True:
        units = [c for c in range(n_colours) for _ in range(cap)]
        rng.shuffle(units)
        tubes = [units[i * cap:(i + 1) * cap] for i in range(n_colours)] + [[] for _ in range(n_empty)]
        if any(len(set(t)) == 1 for t in tubes[:n_colours]):
            continue  # avoid pre-sorted tubes
        res = solve(tubes, cap)
        if res["solvable"] and res["exact"] and len(res["moves"]) >= min_optimal:
            return tubes, len(res["moves"])
