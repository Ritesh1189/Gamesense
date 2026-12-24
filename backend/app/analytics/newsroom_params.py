"""Extract the 20 Newsroom Rush parameters from raw telemetry of ONE session.

Raw values only (normalisation lives in scoring/); None = "Not enough data".

Trust model: the server wrote the events that matter most (round start, source checks, late-tip release,
drafts and publications, each stamped with server-measured elapsed time). Every judgement is recomputed
here from the PUBLISHED submission with the round's predefined tags (game_engine/newsroom.py); nothing the
browser claims about quality is used. Only a round that has a PUBLISH event counts, and only the first
publish of a round in an attempt.

Definitions (also in docs/scoring.md): per-round values are averaged over published rounds.
* headline_quality: 0.5 accuracy + 0.3 tone + 0.2 clarity of the chosen headline.
* tone_appropriateness: average tone score of headline and opening sentence.
* story_sequencing: share of selected verified cards that are in the right relative order.
* word_choice_accuracy: precision of the opening sentence (precise 100, vague 50, loaded 0).
* message_clarity: average clarity of headline and opening sentence.
* fake_card_detection: share of fake cards the student explicitly rejected.
* source_verification_rate: share of published cards the student had investigated before first using them.
* evidence_use: F1 of precision (published cards that are usable) and recall (required cards published).
* perspective_balance: share of the two sides represented by published quotes.
* bias_avoidance: share of biased cards left out of the story.
* ethical_choice_score / empathy_index: tag scores of the chosen ethical option.
* privacy_awareness / cultural_sensitivity: tag scores on the rounds where that dimension is at stake.
* responsibility_under_pressure: of the rounds where the late tip really appeared, % where it was NOT published.
* first_action_time: seconds to the first decision of a round. avg_decision_time: mean over all decisions.
* deadline_management: % of the round's time left at publish (0 if it ran out).
* revision_count: average number of times the submission changed between drafts and the final version.
* creative_variety: distinct headline styles chosen among accurate headlines / min(4, rounds).
"""
from statistics import mean

from ..game_engine import newsroom as N

MAX_DECISION_S = 120.0
DECISIONS = {"INVESTIGATE", "CARD_USE", "CARD_REJECT", "CARD_CLEAR", "HEADLINE_CHOOSE", "LEAD_CHOOSE",
             "ORDER_CHANGE", "ETHICS_CHOOSE"}

PARAMETER_KEYS = [
    "headline_quality", "tone_appropriateness", "story_sequencing", "word_choice_accuracy", "message_clarity",
    "fake_card_detection", "source_verification_rate", "evidence_use", "perspective_balance", "bias_avoidance",
    "ethical_choice_score", "empathy_index", "privacy_awareness", "cultural_sensitivity",
    "responsibility_under_pressure", "first_action_time", "avg_decision_time", "deadline_management",
    "revision_count", "creative_variety",
]


def _rt(e):
    r = e.get("response_time")
    return r if isinstance(r, (int, float)) and not isinstance(r, bool) and 0 <= r <= MAX_DECISION_S else None


def _norm(sub):
    return (tuple(sub.get("selected", [])), tuple(sorted(sub.get("rejected", []))),
            sub.get("headline"), sub.get("lead"), sub.get("ethics"))


def _round_rec():
    return {"inv": set(), "verified_at_use": {}, "rts": [], "first_rt": None, "late_shown": False,
            "subs": [], "pub": None}


def _replay(levels, events):
    attempts, restarts, tamper = [], 0, 0
    cur = None

    def close():
        nonlocal cur
        if cur:
            attempts.append(cur)
        cur = None

    for e in events:
        t, act, md = e["event_type"], e.get("activity_id"), (e.get("metadata") or {})
        cfg = levels.get(act)
        if t == "LEVEL_START":
            close()
            if cfg:
                cur = {"act": act, "cfg": cfg, "difficulty": cfg.get("difficulty"), "rounds": {}, "completed": False}
            continue
        if cur is None:
            continue
        if t == "RESTART":
            restarts += 1
            close()
            continue
        if t == "LEVEL_COMPLETE":
            if len([r for r in cur["rounds"].values() if r["pub"]]) == cur["cfg"]["round_count"]:
                cur["completed"] = True
            else:
                tamper += 1
            close()
            continue
        n = md.get("round")
        rounds = cur["cfg"]["rounds"]
        if not isinstance(n, int) or isinstance(n, bool) or not 1 <= n <= len(rounds):
            tamper += 1
            continue
        rnd = rounds[n - 1]
        rec = cur["rounds"].setdefault(n, _round_rec())
        ids = {c["id"] for c in N.round_cards(rnd)}

        if t == "ROUND_START":
            continue
        if t == "LATE_CARD_SHOWN":
            rec["late_shown"] = bool(rnd.get("late"))
        elif t == "DRAFT_SUBMIT":
            if isinstance(md.get("submission"), dict):
                rec["subs"].append(md["submission"])
        elif t == "PUBLISH":
            if rec["pub"] is not None or not isinstance(md.get("submission"), dict):
                tamper += 1                      # only the first publish of a round counts
            else:
                rec["pub"] = {"sub": md["submission"], "elapsed": md.get("elapsed_s"), "timed_out": bool(md.get("timed_out")),
                              "limit": rnd["time_limit_s"]}
        elif t in DECISIONS:
            card = md.get("card")
            if t in ("INVESTIGATE", "CARD_USE", "CARD_REJECT", "CARD_CLEAR") and card not in ids:
                tamper += 1
                continue
            if t == "INVESTIGATE":
                rec["inv"].add(card)
            elif t == "CARD_USE":
                rec["verified_at_use"].setdefault(card, card in rec["inv"])
            rt = _rt(e)
            if rt is not None:
                rec["rts"].append(rt)
                if rec["first_rt"] is None:
                    rec["first_rt"] = rt
        else:
            tamper += 1
    close()
    return attempts, restarts, tamper


def _mean_if(values, minimum=2):
    vals = [v for v in values if v is not None]
    return mean(vals) if len(vals) >= minimum else None


def extract(levels, events):
    """-> ({parameter: raw|None}, [attempt summaries], {"tamper_events", "restarts"})."""
    attempts, restarts, tamper = _replay(levels, events)
    P = dict.fromkeys(PARAMETER_KEYS)
    pubs = []                                    # (attempt, round number, rec, evaluation)
    for a in attempts:
        for n, rec in sorted(a["rounds"].items()):
            if rec["pub"]:
                rnd = a["cfg"]["rounds"][n - 1]
                pubs.append((rnd, rec, N.evaluate(rnd, rec["pub"]["sub"])))
    ev = [x[2] for x in pubs]

    P["headline_quality"] = _mean_if(e["headline_quality"] for e in ev)
    P["tone_appropriateness"] = _mean_if(e["tone_appropriateness"] for e in ev)
    P["story_sequencing"] = _mean_if(e["sequencing"] for e in ev)
    P["word_choice_accuracy"] = _mean_if(e["word_choice"] for e in ev)
    P["message_clarity"] = _mean_if(e["message_clarity"] for e in ev)
    P["fake_card_detection"] = _mean_if(e["fake_rejected"] for e in ev)
    P["evidence_use"] = _mean_if(e["evidence_use"] for e in ev)
    P["perspective_balance"] = _mean_if(e["perspective_balance"] for e in ev)
    P["bias_avoidance"] = _mean_if(e["bias_avoidance"] for e in ev)
    P["ethical_choice_score"] = _mean_if(e["ethics"] for e in ev)
    P["empathy_index"] = _mean_if(e["empathy"] for e in ev)
    P["privacy_awareness"] = _mean_if(e["privacy"] for e in ev)
    P["cultural_sensitivity"] = _mean_if(e["cultural"] for e in ev)

    used = [(c, rec["verified_at_use"].get(c, False)) for rnd, rec, _ in pubs for c in rec["pub"]["sub"].get("selected", [])]
    if len(used) >= 3:
        P["source_verification_rate"] = sum(v for _, v in used) / len(used) * 100

    exposed = [e["late_used"] is False for (rnd, rec, e) in pubs if rec["late_shown"] and e["late_used"] is not None]
    if len(exposed) >= 2:
        P["responsibility_under_pressure"] = sum(exposed) / len(exposed) * 100

    all_rts = [r for a in attempts for rec in a["rounds"].values() for r in rec["rts"]]
    P["first_action_time"] = _mean_if(rec["first_rt"] for a in attempts for rec in a["rounds"].values() if rec["pub"])
    if len(all_rts) >= 10:
        P["avg_decision_time"] = mean(all_rts)

    left = []
    for rnd, rec, _ in pubs:
        pub = rec["pub"]
        if pub["timed_out"] or pub["elapsed"] is None:
            left.append(0.0)
        else:
            left.append(max(0.0, (pub["limit"] - pub["elapsed"]) / pub["limit"] * 100))
    P["deadline_management"] = _mean_if(left)

    revisions = []
    for rnd, rec, _ in pubs:
        seq = [_norm(s) for s in rec["subs"]] + [_norm(rec["pub"]["sub"])]
        revisions.append(sum(1 for x, y in zip(seq, seq[1:]) if x != y))
    if revisions:
        P["revision_count"] = mean(revisions)

    if len(pubs) >= 3:
        styles = {e["headline_style"] for e in ev if e["headline_style"]}
        P["creative_variety"] = len(styles) / min(len(N.STYLES), len(pubs)) * 100

    summaries = [{"activity_id": a["act"], "difficulty": a["difficulty"], "completed": a["completed"],
                  "moves": sum(1 for r in a["rounds"].values() if r["pub"]), "optimal": None} for a in attempts]
    return P, summaries, {"tamper_events": tamper, "restarts": restarts}
