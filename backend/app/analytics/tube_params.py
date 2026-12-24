"""Extract the 20 Test Tube Color Sorter parameters from raw telemetry.

Input is the ordered event list of ONE session; output is RAW values only. Normalisation
to 0-100 and skill grouping belong to the scoring engine (Phase 6), so rules can change
without touching this file. A parameter with too little evidence is returned as None and
is stored as "Not enough data" - never as an invented number.

Everything is recomputed by replaying the student's POUR events through the real game
rules; a client-reported claim is never trusted (an illegal POUR in the log is ignored and
counted in `tamper_events`).

Definitions worth knowing (also documented in docs/scoring.md):
* wasteful action: an invalid move, an undo, an immediate reversal of the previous pour,
  or a pour that recreates a board position already seen in this attempt.
* stuck episode ("deadlock" proxy): 3+ wasteful actions in a row. Recovery time is the time
  spent in the episode plus the first productive decision after it.
* planning_horizon: longest run of consecutive non-wasteful pours (behavioural proxy).
* Response times above MAX_DECISION_S are treated as pauses/technical delays and excluded.
"""
from collections import Counter
from statistics import mean

from ..game_engine.tube_sorter import apply_pour, canon, is_solved, pour_amount

MAX_DECISION_S = 120.0
IMPULSIVE_UNDO_S = 3.0
STUCK_RUN = 3

PARAMETER_KEYS = [
    "first_move_time", "avg_decision_time", "planning_horizon", "level_completion_time", "step_efficiency",
    "total_moves", "optimal_moves", "redundant_moves", "helper_tube_usage", "board_exploration",
    "invalid_move_attempts", "undo_count", "move_reversal", "deadlock_rate", "recovery_time", "error_adaptation",
    "working_memory", "undo_pattern", "persistence", "cognitive_fatigue",
]


def _rt(e):
    r = e.get("response_time")
    return r if isinstance(r, (int, float)) and 0 <= r <= MAX_DECISION_S else None


def _replay(levels, events):
    attempts, cur = [], None
    probes, restarts, tamper = [], 0, 0

    def close():
        nonlocal cur
        if cur:
            attempts.append(cur)
        cur = None

    for e in events:
        t, act = e["event_type"], e.get("activity_id")
        md = e.get("metadata") or {}
        if t == "LEVEL_START":
            close()
            lvl = levels.get(act)
            if not lvl:
                continue
            tubes = [list(x) for x in lvl["tubes"]]
            cur = {"act": act, "difficulty": lvl.get("difficulty"), "cap": lvl["capacity"],
                   "optimal": lvl["optimal_moves"], "state": tubes, "n_tubes": len(tubes),
                   "stack": [], "seen": Counter([canon(tubes)]), "pours": [], "actions": [],
                   "invalid": [], "undos": 0, "impulsive_undos": 0, "reversals": 0, "redundant": 0,
                   "into_empty": 0, "touched": set(), "completed": False, "duration": None,
                   "last_pour_ts": None, "hints": 0, "prev": None}
        elif t == "MEMORY_PROBE":
            lvl = levels.get(act)
            try:
                correct = lvl["tubes"][int(md["tube"])][0] == int(md["chosen_colour"])
                probes.append(bool(correct))
            except (KeyError, TypeError, ValueError, IndexError):
                tamper += 1
        elif cur is None:
            continue
        elif t == "POUR":
            try:
                src, dst = int(md["source"]), int(md["destination"])
            except (KeyError, TypeError, ValueError):
                tamper += 1
                continue
            if pour_amount(cur["state"], src, dst, cur["cap"]) == 0:
                tamper += 1
                continue
            into_empty = not cur["state"][dst]
            before = cur["state"]
            cur["state"], _ = apply_pour(before, src, dst, cur["cap"])
            key = canon(cur["state"])
            reversal = bool(cur["prev"] and cur["prev"] == (dst, src))
            revisit = cur["seen"][key] > 0
            cur["seen"][key] += 1
            cur["stack"].append((before, key, (src, dst), into_empty, reversal, revisit))
            cur["pours"].append({"rt": _rt(e), "into_empty": into_empty})
            cur["touched"].update((src, dst))
            cur["reversals"] += reversal
            cur["redundant"] += revisit
            cur["into_empty"] += into_empty
            cur["prev"] = (src, dst)
            cur["last_pour_ts"] = e["timestamp"]
            cur["actions"].append({"wasteful": reversal or revisit, "rt": _rt(e)})
        elif t == "INVALID_MOVE":
            cur["invalid"].append((md.get("source"), md.get("destination")))
            cur["actions"].append({"wasteful": True, "rt": _rt(e)})
        elif t == "UNDO":
            if cur["stack"]:
                before, key, _mv, into_empty, reversal, revisit = cur["stack"].pop()
                cur["seen"][key] -= 1
                cur["state"] = before
                cur["pours"].pop()
                cur["reversals"] -= reversal
                cur["redundant"] -= revisit
                cur["into_empty"] -= into_empty
                cur["prev"] = cur["stack"][-1][2] if cur["stack"] else None
            cur["undos"] += 1
            lp = cur["last_pour_ts"]
            if lp and (e["timestamp"] - lp).total_seconds() <= IMPULSIVE_UNDO_S:
                cur["impulsive_undos"] += 1
            cur["actions"].append({"wasteful": True, "rt": _rt(e)})
        elif t == "HINT_USED":
            cur["hints"] += 1
        elif t == "RESTART":
            restarts += 1
            close()
        elif t == "LEVEL_COMPLETE":
            if is_solved(cur["state"]):  # verified by replay, not by the client's word
                cur["completed"] = True
                d = md.get("duration_s")
                cur["duration"] = d if isinstance(d, (int, float)) and 0 < d < 3600 else None
            else:
                tamper += 1
            close()
    close()
    return attempts, probes, restarts, tamper


def _stuck_episodes(attempts):
    """Return (#episodes, [recovery seconds], #actions)."""
    episodes, recoveries, total = 0, [], 0
    for a in attempts:
        acts = a["actions"]
        total += len(acts)
        i = 0
        while i < len(acts):
            if not acts[i]["wasteful"]:
                i += 1
                continue
            j = i
            while j < len(acts) and acts[j]["wasteful"]:
                j += 1
            if j - i >= STUCK_RUN:
                episodes += 1
                if j < len(acts):  # recovered with a productive move
                    secs = [x["rt"] for x in acts[i:j + 1] if x["rt"] is not None]
                    if secs:
                        recoveries.append(sum(secs))
            i = j
    return episodes, recoveries, total


def extract(levels, events):
    """levels: {activity_id: {"tubes","capacity","optimal_moves","difficulty"}}; events: ordered dicts.
    Returns ({parameter_key: raw|None}, [attempt summaries], {"tamper_events", "restarts"})."""
    attempts, probes, restarts, tamper = _replay(levels, events)
    done = [a for a in attempts if a["completed"]]
    all_pours = [p for a in attempts for p in a["pours"]]
    n_moves = len(all_pours)
    # Every pour, invalid move and undo is a decision, so all of them feed the average.
    inv_rts = [x["rt"] for a in attempts for x in a["actions"] if x["rt"] is not None]
    n_invalid = sum(len(a["invalid"]) for a in attempts)

    P = dict.fromkeys(PARAMETER_KEYS)

    firsts = [a["pours"][0]["rt"] for a in attempts if a["pours"] and a["pours"][0]["rt"] is not None]
    if len(firsts) >= 2:
        P["first_move_time"] = mean(firsts)
    if len(inv_rts) >= 10:
        P["avg_decision_time"] = mean(inv_rts)

    if len(done) >= 2:
        horizons = []
        for a in done:
            best = run = 0
            for act in a["actions"]:
                run = 0 if act["wasteful"] else run + 1
                best = max(best, run)
            horizons.append(best)
        P["planning_horizon"] = mean(horizons)
    durs = [a["duration"] for a in done if a["duration"] is not None]
    if durs:
        P["level_completion_time"] = mean(durs)
    if done:
        P["step_efficiency"] = mean(min(100.0, a["optimal"] / max(1, len(a["pours"])) * 100) for a in done)
        P["optimal_moves"] = float(sum(a["optimal"] for a in done))
    if n_moves:
        P["total_moves"] = float(n_moves)
    if n_moves >= 10:
        P["redundant_moves"] = float(sum(a["redundant"] for a in attempts))
        P["helper_tube_usage"] = sum(a["into_empty"] for a in attempts) / n_moves * 100
        P["move_reversal"] = float(sum(a["reversals"] for a in attempts))
    explored = [len(a["touched"]) / a["n_tubes"] * 100 for a in attempts if len(a["pours"]) >= 3]
    if explored:
        P["board_exploration"] = mean(explored)
    if attempts:
        P["invalid_move_attempts"] = float(n_invalid)
        P["undo_count"] = float(sum(a["undos"] for a in attempts))

    episodes, recoveries, n_actions = _stuck_episodes(attempts)
    if n_actions >= 20:
        P["deadlock_rate"] = episodes / n_actions * 100
    if recoveries:
        P["recovery_time"] = mean(recoveries)

    if n_invalid >= 3:
        repeats = sum(c - 1 for a in attempts for c in Counter(a["invalid"]).values())
        P["error_adaptation"] = (1 - repeats / n_invalid) * 100
    if len(probes) >= 3:
        P["working_memory"] = sum(probes) / len(probes) * 100
    total_undos = sum(a["undos"] for a in attempts)
    if total_undos >= 3:
        P["undo_pattern"] = sum(a["impulsive_undos"] for a in attempts) / total_undos * 100
    if len(attempts) >= 2:
        P["persistence"] = len(done) / len(attempts) * 100

    # Fatigue: compare like with like - same difficulty, first vs last completed attempt.
    by_diff = Counter(a["difficulty"] for a in done)
    if by_diff:
        diff, cnt = by_diff.most_common(1)[0]
        same = [a for a in done if a["difficulty"] == diff]
        if cnt >= 3:
            f, l = [[p["rt"] for p in a["pours"] if p["rt"] is not None] for a in (same[0], same[-1])]
            if len(f) >= 3 and len(l) >= 3 and mean(f) > 0:
                P["cognitive_fatigue"] = (mean(l) - mean(f)) / mean(f) * 100

    summaries = [{"activity_id": a["act"], "difficulty": a["difficulty"], "completed": a["completed"],
                  "moves": len(a["pours"]), "optimal": a["optimal"]} for a in attempts]
    return P, summaries, {"tamper_events": tamper, "restarts": restarts}
