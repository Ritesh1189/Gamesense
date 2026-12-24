"""Super Algebrawl: pure game rules, equation validation, reference solver, level generator.

An attack is a left-to-right chain:  start unit, then steps of (operation, operand unit),
e.g. Mouse 6 x Hedgehog 4 = 24, or (6 x 4) - 3 = 21, or 5 -> x2 -> 25 (squaring needs no operand).

Rules (documented design decisions):
* Each unit may be used at most once per attack.
* Values are whole numbers >= 0. Subtraction may not go below 0. Division must be exact
  (no fractions) and never by zero. Values above MAX_VALUE are rejected.
* Result == target: enemy defeated. Result < target: the attack fails (no penalty).
  Result > target: CORRUPTION - the Boar King loses 1 heart.
"""
import random

MAX_VALUE = 100_000
OPS = ("add", "sub", "mul", "div", "sq")
SYMBOL = {"add": "+", "sub": "-", "mul": "x", "div": "/", "sq": "sq"}
KINDS = ["KING", "MOUSE", "HEDGEHOG", "MOUSE", "HEDGEHOG"]
MAX_SOLVER_STEPS = 5


def apply_op(value, op, operand=None):
    """-> (new_value, None) or (None, error_code)."""
    if op == "sq":
        new = value * value
    else:
        if operand is None:
            return None, "missing_operand"
        if op == "add":
            new = value + operand
        elif op == "sub":
            new = value - operand
            if new < 0:
                return None, "negative"
        elif op == "mul":
            new = value * operand
        elif op == "div":
            if operand == 0:
                return None, "div_zero"
            if value % operand:
                return None, "not_exact"
            new = value // operand
        else:
            return None, "unknown_op"
    if new > MAX_VALUE:
        return None, "too_large"
    return new, None


def evaluate(values, start, steps, allowed_ops):
    """Validate and evaluate an attack chain.

    values: unit values; start: unit index; steps: [{"op": str, "unit": int|None}].
    -> (result, None) or (None, error_code). Never raises on bad input.
    """
    if not isinstance(start, int) or isinstance(start, bool) or not 0 <= start < len(values):
        return None, "bad_unit"
    if not isinstance(steps, list) or not steps:
        return None, "empty"
    used, value = {start}, values[start]
    for s in steps:
        op = s.get("op") if isinstance(s, dict) else None
        if op not in allowed_ops:
            return None, "op_not_allowed"
        operand = None
        if op != "sq":
            u = s.get("unit")
            if not isinstance(u, int) or isinstance(u, bool) or not 0 <= u < len(values):
                return None, "bad_unit"
            if u in used:
                return None, "unit_reused"
            used.add(u)
            operand = values[u]
        value, err = apply_op(value, op, operand)
        if err:
            return None, err
    return value, None


def outcome(result, target):
    return "SUCCESS" if result == target else "UNDER" if result < target else "OVER"


def solve_all(values, allowed_ops, max_steps=MAX_SOLVER_STEPS):
    """Every value reachable with <= max_steps operations.

    Returns {value: {"steps": n, "units": distinct units used, "start": i, "chain": [...]}}
    keeping, per value, the fewest steps (ties: fewest units). Exhaustive, so "optimal" is exact.
    """
    best_state = {}   # (value, used_mask) -> fewest steps seen, prunes repeated work
    reach = {}

    def note(value, steps, mask, start, chain):
        units = bin(mask).count("1")
        cur = reach.get(value)
        if cur is None or (steps, units) < (cur["steps"], cur["units"]):
            reach[value] = {"steps": steps, "units": units, "start": start, "chain": list(chain)}

    def dfs(value, mask, chain, start):
        if len(chain) >= max_steps:
            return
        for op in allowed_ops:
            candidates = [None] if op == "sq" else [j for j in range(len(values)) if not mask >> j & 1]
            for j in candidates:
                new, err = apply_op(value, op, None if j is None else values[j])
                if err or (op == "sq" and new == value):
                    continue
                m = mask if j is None else mask | 1 << j
                steps = len(chain) + 1
                if best_state.get((new, m), 99) <= steps:
                    continue
                best_state[(new, m)] = steps
                chain.append({"op": op, "unit": j})
                note(new, steps, m, start, chain)
                dfs(new, m, chain, start)
                chain.pop()

    for i in range(len(values)):
        dfs(values[i], 1 << i, [], i)
    return reach


# Curriculum: (difficulty, allowed ops, squad size, [wave plans]); a wave plan is the list of
# optimal-step depths of its phases (more than one phase = boss).
LEVEL_PLANS = [
    ("EASY", ("add", "sub", "mul"), 3, [[1], [1]]),
    ("EASY", ("add", "sub", "mul"), 3, [[1], [2]]),
    ("EASY", ("add", "sub", "mul"), 4, [[1], [2, 2]]),
    ("MEDIUM", ("add", "sub", "mul", "div"), 4, [[2], [2]]),
    ("MEDIUM", ("add", "sub", "mul", "div"), 4, [[2], [3]]),
    ("MEDIUM", ("add", "sub", "mul", "div"), 4, [[2], [3, 3]]),
    ("HARD", OPS, 5, [[2], [3]]),
    ("HARD", OPS, 5, [[3], [3]]),
    ("HARD", OPS, 5, [[3], [3, 4]]),
]
KING_HP = 3


def generate_phase(allowed_ops, size, depth, seed):
    """Deterministic squad + target whose shortest solution has exactly `depth` operations."""
    rng = random.Random(seed)
    hi = 9 if size <= 3 else 12
    while True:
        values = [rng.randint(2, hi) for _ in range(size)]
        reach = solve_all(values, allowed_ops, max_steps=depth)
        cands = sorted(v for v, r in reach.items()
                       if r["steps"] == depth and 2 <= v <= 999 and v not in values)
        if cands:
            target = rng.choice(cands)
            r = reach[target]
            return {"squad": [{"kind": KINDS[i], "value": v} for i, v in enumerate(values)],
                    "target": target, "optimal_steps": r["steps"], "optimal_units": r["units"],
                    "optimal_chain": {"start": r["start"], "steps": r["chain"]}}


def generate_level(level_no):
    difficulty, ops, size, waves = LEVEL_PLANS[level_no - 1]
    out = []
    for w, depths in enumerate(waves):
        phases = [generate_phase(ops, size, d, seed=5000 + level_no * 100 + w * 10 + p)
                  for p, d in enumerate(depths)]
        out.append({"boss": len(depths) > 1, "phases": phases})
    return {"difficulty": difficulty, "allowed_ops": list(ops), "king_hp": KING_HP, "waves": out,
            "optimal_steps_total": sum(p["optimal_steps"] for w in out for p in w["phases"])}


# ---------------------------------------------------------------- hints
def _completion(values, allowed_ops, target, value, used, max_steps):
    """Shortest list of further steps that takes `value` (units in `used` already spent) to `target`, or None."""
    for depth in range(1, max_steps + 1):
        def go(val, spent, remaining):
            if remaining == 0:
                return [] if val == target else None
            for op in allowed_ops:
                if op == "sq":
                    new, err = apply_op(val, "sq")
                    if err or new == val:
                        continue
                    rest = go(new, spent, remaining - 1)
                    if rest is not None:
                        return [{"op": "sq", "unit": None}] + rest
                else:
                    for j in range(len(values)):
                        if j in spent:
                            continue
                        new, err = apply_op(val, op, values[j])
                        if err:
                            continue
                        rest = go(new, spent | {j}, remaining - 1)
                        if rest is not None:
                            return [{"op": op, "unit": j}] + rest
            return None
        plan = go(value, set(used), depth)
        if plan is not None:
            return plan
    return None


def next_hint(values, allowed_ops, target, start=None, steps=()):
    """One hint for a battle, from whatever the student has built so far.

    -> {"kind": "start", "start": i, "remaining": n}                      pick this unit first
       {"kind": "step", "step": {"op", "unit"}, "remaining": n}           add this card next (shortest way on)
       {"kind": "attack"}                                                 the target is already reached
       {"kind": "restart", "start": i, "remaining": n}                    this partial answer cannot reach the target:
                                                                          undo it and begin with this unit
    Only ONE step is ever revealed, never the whole answer. Raises ValueError for an invalid partial chain.
    """
    steps = list(steps)

    def fresh():
        for depth in range(1, MAX_SOLVER_STEPS + 1):
            for i, v in enumerate(values):
                plan = _completion(values, allowed_ops, target, v, {i}, depth)
                if plan is not None and len(plan) == depth:
                    return i, plan
        return None, None

    if start is None:
        i, plan = fresh()
        return {"kind": "start", "start": i, "remaining": len(plan)} if plan else {"kind": "none"}
    if steps:
        value, err = evaluate(values, start, steps, allowed_ops)
    else:
        value, err = (values[start], None) if isinstance(start, int) and 0 <= start < len(values) else (None, "bad_unit")
    if err:
        raise ValueError(err)
    if steps and value == target:
        return {"kind": "attack"}
    used = {start} | {s["unit"] for s in steps if s["op"] != "sq"}
    plan = _completion(values, allowed_ops, target, value, used, MAX_SOLVER_STEPS - len(steps))
    if plan:
        return {"kind": "step", "step": plan[0], "remaining": len(plan)}
    i, plan = fresh()
    return {"kind": "restart", "start": i, "remaining": len(plan)} if plan else {"kind": "none"}
