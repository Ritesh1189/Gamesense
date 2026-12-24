"""Extract the 20 Super Algebrawl parameters from raw telemetry of ONE session.

Raw values only (normalisation lives in scoring/). A parameter with too little evidence is None
and is stored as "Not enough data". Nothing the client claims is trusted: every ATTACK equation is
replayed through the real rules (game_engine/algebrawl.py) against the stored level, and the
student's partial equation is rebuilt from START_UNIT / EQUATION_STEP / UNDO events.

Definitions (also in docs/scoring.md):
* attack: one submitted equation; SUCCESS (== target), UNDER (< target), OVER (> target, corruption).
* clean attack: built with no undo and no rejected step.
* strategic undo: an undo made while the partial result already exceeded the enemy's target.
* immediate backtracking: share of steps/start picks undone within IMMEDIATE_UNDO_S of being made.
* adaptive strategy: after a failed attack, the share of next attacks (same enemy) that use a
  different equation instead of repeating it.
* error recovery: seconds of thinking from a failed attack until the next success on that enemy.
* unit resource management: units needed by the best solution / units the student used (wins only).
* Response times above MAX_DECISION_S (and calculation times above MAX_CALC_S) are treated as pauses.
"""
from collections import Counter
from statistics import mean

from ..game_engine.algebrawl import evaluate, outcome

MAX_DECISION_S = 120.0
MAX_CALC_S = 300.0
IMMEDIATE_UNDO_S = 2.0
NONLINEAR = {"mul", "div", "sq"}

PARAMETER_KEYS = [
    "arithmetic_response_time", "total_operations", "optimal_equation_path", "operation_efficiency",
    "nonlinear_math_preference", "multi_step_depth", "constraint_violations", "undo_count",
    "strategic_undo_ratio", "target_mismatch_rate", "error_recovery_time", "avg_calculation_time",
    "session_persistence", "numerical_working_memory", "level_completion_time", "immediate_backtracking",
    "strategic_planning_horizon", "adaptive_strategy", "unit_resource_management", "cognitive_fatigue",
]


def _rt(e):
    r = e.get("response_time")
    return r if isinstance(r, (int, float)) and not isinstance(r, bool) and 0 <= r <= MAX_DECISION_S else None


def _int(md, key):
    v = md.get(key)
    return v if isinstance(v, int) and not isinstance(v, bool) else None


def _phase(cfg, w, p):
    try:
        return cfg["waves"][w]["phases"][p] if w is not None and p is not None and w >= 0 and p >= 0 else None
    except (IndexError, KeyError, TypeError):
        return None


def _values(phase):
    return [u["value"] for u in phase["squad"]]


def _replay(levels, events):
    attempts, probes, restarts, tamper = [], [], 0, 0
    cur = None

    def close():
        nonlocal cur
        if cur:
            attempts.append(cur)
        cur = None

    for e in events:
        t, act, md = e["event_type"], e.get("activity_id"), (e.get("metadata") or {})
        ts = e["timestamp"]
        cfg = levels.get(act)

        if t == "LEVEL_START":
            close()
            if cfg:
                cur = {"act": act, "cfg": cfg, "difficulty": cfg.get("difficulty"), "phase": None,
                       "partial": None, "attacks": [], "step_rts": [], "ops": [], "built": 0, "starts": 0, "invalid": 0,
                       "undos": 0, "immediate": 0, "strategic": 0, "won": set(), "dirty": False,
                       "last_build": None, "completed": False, "duration": None}
        elif t == "MEMORY_PROBE":
            ph = _phase(cfg, _int(md, "wave"), _int(md, "phase")) if cfg else None
            chosen = _int(md, "chosen")
            if ph is None or chosen is None or md.get("kind") not in ("target", "king_value"):
                tamper += 1
            else:
                truth = ph["target"] if md["kind"] == "target" else ph["squad"][0]["value"]
                probes.append(chosen == truth)
        elif cur is None:
            continue
        elif t == "BATTLE_START":
            w, p = _int(md, "wave"), _int(md, "phase")
            if _phase(cur["cfg"], w, p) is None:
                tamper += 1
                continue
            cur["phase"], cur["partial"], cur["dirty"], cur["last_build"] = (w, p), None, False, None
        elif t in ("START_UNIT", "EQUATION_STEP", "UNDO", "ATTACK"):
            ph = _phase(cur["cfg"], *(cur["phase"] or (None, None)))
            if ph is None:
                tamper += 1
                continue
            values, allowed = _values(ph), cur["cfg"]["allowed_ops"]
            part = cur["partial"]
            if t == "START_UNIT":
                u = _int(md, "unit")
                if u is None or not 0 <= u < len(values):
                    tamper += 1
                    continue
                cur["partial"], cur["last_build"] = {"start": u, "steps": []}, ts
                cur["starts"] += 1
            elif t == "EQUATION_STEP":
                step = {"op": md.get("op"), "unit": md.get("unit")}
                res, err = (None, "no_start") if part is None else evaluate(values, part["start"], part["steps"] + [step], allowed)
                if err:
                    tamper += 1
                    continue
                part["steps"].append(step)
                cur["built"] += 1
                cur["ops"].append(step["op"])
                rt = _rt(e)
                if rt is not None:
                    cur["step_rts"].append((step["op"], rt))
                cur["last_build"] = ts
            elif t == "UNDO":
                if part is None:
                    tamper += 1
                    continue
                value = values[part["start"]]
                if part["steps"]:
                    value, _ = evaluate(values, part["start"], part["steps"], allowed)
                    part["steps"].pop()
                else:
                    cur["partial"] = None
                cur["undos"] += 1
                cur["dirty"] = True
                if cur["last_build"] and (ts - cur["last_build"]).total_seconds() <= IMMEDIATE_UNDO_S:
                    cur["immediate"] += 1
                if value is not None and value > ph["target"]:
                    cur["strategic"] += 1
                cur["last_build"] = ts
            else:  # ATTACK, replayed from the chain it carries
                steps = md.get("steps") if isinstance(md.get("steps"), list) else []
                res, err = evaluate(values, md.get("start"), steps, allowed)
                if err:
                    tamper += 1
                    cur["partial"], cur["dirty"] = None, False
                    continue
                out = outcome(res, ph["target"])
                calc = md.get("calc_time_s")
                calc = calc if isinstance(calc, (int, float)) and not isinstance(calc, bool) and 0 <= calc <= MAX_CALC_S else None
                cur["attacks"].append({
                    "phase": cur["phase"], "outcome": out, "n_steps": len(steps), "calc": calc,
                    "units": len(steps) + 1 - sum(1 for s in steps if s.get("op") == "sq"),
                    "sig": (md["start"], tuple((s.get("op"), s.get("unit")) for s in steps)),
                    "clean": not cur["dirty"], "opt_steps": ph["optimal_steps"], "opt_units": ph["optimal_units"]})
                if out == "SUCCESS":
                    cur["won"].add(cur["phase"])
                cur["partial"], cur["dirty"], cur["last_build"] = None, False, None
        elif t == "INVALID_STEP":
            cur["invalid"] += 1
            cur["dirty"] = True
        elif t == "RESTART":
            restarts += 1
            close()
        elif t == "LEVEL_COMPLETE":
            need = {(w, p) for w, wave in enumerate(cur["cfg"]["waves"]) for p in range(len(wave["phases"]))}
            if need <= cur["won"]:  # verified by replay, not by the client's word
                cur["completed"] = True
                d = md.get("duration_s")
                cur["duration"] = d if isinstance(d, (int, float)) and not isinstance(d, bool) and 0 < d < 7200 else None
            else:
                tamper += 1
            close()
    close()
    return attempts, probes, restarts, tamper


def _recoveries(attempts):
    out = []
    for a in attempts:
        seq = a["attacks"]
        for i, atk in enumerate(seq):
            if atk["outcome"] == "SUCCESS":
                continue
            total, ok = 0.0, True
            for nxt in seq[i + 1:]:
                if nxt["phase"] != atk["phase"]:
                    break
                if nxt["calc"] is None:
                    ok = False
                    break
                total += nxt["calc"]
                if nxt["outcome"] == "SUCCESS":
                    if ok:
                        out.append(total)
                    break
    return out


def _adaptation_pairs(attempts):
    changed = total = 0
    for a in attempts:
        seq = a["attacks"]
        for prev, nxt in zip(seq, seq[1:]):
            if prev["outcome"] != "SUCCESS" and prev["phase"] == nxt["phase"]:
                total += 1
                changed += prev["sig"] != nxt["sig"]
    return changed, total


def extract(levels, events):
    """-> ({parameter: raw|None}, [attempt summaries], {"tamper_events", "restarts"})."""
    attempts, probes, restarts, tamper = _replay(levels, events)
    done = [a for a in attempts if a["completed"]]
    attacks = [x for a in attempts for x in a["attacks"]]
    wins = [x for x in attacks if x["outcome"] == "SUCCESS"]
    built = sum(a["built"] for a in attempts)
    undos = sum(a["undos"] for a in attempts)
    P = dict.fromkeys(PARAMETER_KEYS)

    basic = [rt for a in attempts for op, rt in a["step_rts"] if op != "sq"]
    if len(basic) >= 10:
        P["arithmetic_response_time"] = mean(basic)
    if attacks:
        P["total_operations"] = float(sum(x["n_steps"] for x in attacks))
    if done:
        P["optimal_equation_path"] = float(sum(a["cfg"]["optimal_steps_total"] for a in done))
    if wins:
        P["operation_efficiency"] = mean(min(100.0, x["opt_steps"] / x["n_steps"] * 100) for x in wins)
        P["multi_step_depth"] = float(max(x["n_steps"] for x in wins))
    if built >= 10:
        ops = Counter(op for a in attempts for op in a["ops"])
        P["nonlinear_math_preference"] = sum(ops[o] for o in NONLINEAR) / sum(ops.values()) * 100
    undoable = built + sum(a["starts"] for a in attempts)   # things a student can take back
    if undoable >= 10:
        P["immediate_backtracking"] = sum(a["immediate"] for a in attempts) / undoable * 100
    if attempts:
        P["constraint_violations"] = float(sum(a["invalid"] for a in attempts))
        P["undo_count"] = float(undos)
    if undos >= 3:
        P["strategic_undo_ratio"] = sum(a["strategic"] for a in attempts) / undos * 100
    if len(attacks) >= 3:
        P["target_mismatch_rate"] = (1 - len(wins) / len(attacks)) * 100
    rec = _recoveries(attempts)
    if rec:
        P["error_recovery_time"] = mean(rec)
    calcs = [x["calc"] for x in attacks if x["calc"] is not None]
    if len(calcs) >= 3:
        P["avg_calculation_time"] = mean(calcs)
    if len(attempts) >= 2:
        P["session_persistence"] = len(done) / len(attempts) * 100
    if len(probes) >= 3:
        P["numerical_working_memory"] = sum(probes) / len(probes) * 100
    durs = [a["duration"] for a in done if a["duration"] is not None]
    if durs:
        P["level_completion_time"] = mean(durs)
    clean = [x["n_steps"] for x in wins if x["clean"]]
    if clean:
        P["strategic_planning_horizon"] = mean(clean)
    changed, pairs = _adaptation_pairs(attempts)
    if pairs >= 3:
        P["adaptive_strategy"] = changed / pairs * 100
    if len(wins) >= 2:
        P["unit_resource_management"] = mean(min(100.0, x["opt_units"] / x["units"] * 100) for x in wins)

    by_diff = Counter(a["difficulty"] for a in done)
    if by_diff:
        diff, cnt = by_diff.most_common(1)[0]
        same = [a for a in done if a["difficulty"] == diff]
        if cnt >= 3:
            f, l = ([rt for _, rt in a["step_rts"]] for a in (same[0], same[-1]))
            if len(f) >= 3 and len(l) >= 3 and mean(f) > 0:
                P["cognitive_fatigue"] = (mean(l) - mean(f)) / mean(f) * 100

    summaries = [{"activity_id": a["act"], "difficulty": a["difficulty"], "completed": a["completed"],
                  "moves": len(a["attacks"]), "optimal": a["cfg"]["optimal_steps_total"]} for a in attempts]
    return P, summaries, {"tamper_events": tamper, "restarts": restarts}
