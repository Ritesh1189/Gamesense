"""Builds the report data ("snapshot") for one student from SAVED records only.

Sources: students/schools/classes, game_sessions, game_attempts, game_parameter_results, skill_scores,
career_recommendations, student_interests and the raw gameplay_events. Nothing is typed in or estimated here:
a value that the records cannot support is left as None and printed as "Not enough data". Games the student has
not finished are not shown.

The snapshot is stored with the report, and the PDF is rendered from it, so a report can always be re-created
exactly as it was issued.
"""
import hashlib
import json
from datetime import datetime, timezone
from statistics import mean

from ..analytics import algebrawl_params, bazaar_params, newsroom_params, tube_params
from ..game_engine import algebrawl as alg_engine
from ..game_engine import newsroom as news_engine
from ..models import (Game, GameAttempt, GameLevel, GameParameterResult, GameSession, GameplayEvent,
                      SkillCategory, SkillScore, Student, StudentInterest)
from ..scoring import config as C
from ..scoring.engine import RANK, _latest_session
from . import content as T

MAX_RT = 120.0


# ---------------------------------------------------------------- helpers
def _aware(dt):
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def session_events(session):
    rows = (GameplayEvent.query.filter_by(session_id=session.id)
            .order_by(GameplayEvent.client_timestamp, GameplayEvent.id).all())
    return [{"event_type": r.event_type, "activity_id": r.activity_id, "response_time": r.response_time,
             "timestamp": _aware(r.client_timestamp), "metadata": r.event_metadata or {}} for r in rows]


def levels_config(game):
    return {l.level_key: {**l.config, "difficulty": l.difficulty} for l in GameLevel.query.filter_by(game_id=game.id)}


def _money(paise):
    return f"Rs {paise / 100:,.0f}"


def _raw_by_session(session):
    return {r.parameter_key: r.raw_value for r in
            GameParameterResult.query.filter_by(session_id=session.id, scoring_version=C.RAW_VERSION)}


# ---------------------------------------------------------------- per-game "examples" (page 4)
def _examples_tube(levels, events):
    _params, summaries, _meta = tube_params.extract(levels, events)
    hints = {}
    cur = None
    for e in events:
        if e["event_type"] == "LEVEL_START":
            cur = e["activity_id"]
        elif e["event_type"] == "HINT_USED" and cur:
            hints[cur] = hints.get(cur, 0) + 1
    out = []
    for a in [s for s in summaries if s["completed"]][:5]:
        ratio = a["optimal"] / max(1, a["moves"])
        h = hints.get(a["activity_id"], 0)
        out.append({"title": f"{a['activity_id'].replace('LEVEL-', 'Level ')} ({a['difficulty'].title()})",
                    "detail": f"Solved in {a['moves']} moves; the shortest possible is {a['optimal']}." + (f" Hints used: {h}." if h else ""),
                    "result": "correct" if ratio >= 0.9 and not h else "partly" if ratio >= 0.6 else "incorrect",
                    "learn": "Fewer moves means you planned the pours before making them."})
    return out


OP_SYMBOL = {"add": "+", "sub": "-", "mul": "×", "div": "÷"}


def _equation_text(values, start, steps):
    """e.g. 6 x 4, or (3 + 2) squared written as (3 + 2)²."""
    text = str(values[start])
    for s in steps:
        text = f"({text})²" if s["op"] == "sq" else f"{text} {OP_SYMBOL[s['op']]} {values[s['unit']]}"
    return text


def _examples_alg(levels, events):
    out, cur = [], None
    won = missed = 0
    for e in events:
        md = e.get("metadata") or {}
        if e["event_type"] == "LEVEL_START":
            cur = levels.get(e["activity_id"])
        elif e["event_type"] == "ATTACK" and cur:
            try:
                ph = cur["waves"][md["wave"]]["phases"][md["phase"]]
            except (KeyError, IndexError, TypeError):
                continue
            values = [u["value"] for u in ph["squad"]]
            res, err = alg_engine.evaluate(values, md.get("start"), md.get("steps") or [], cur["allowed_ops"])
            if err:
                continue
            outcome = alg_engine.outcome(res, ph["target"])
            eq = _equation_text(values, md["start"], md["steps"]) + f" = {res}"
            if outcome == "SUCCESS" and won < 3:
                won += 1
                out.append({"title": f"Target {ph['target']}", "detail": f"{eq}. Enemy defeated.", "result": "correct",
                            "learn": "You reached the target exactly."})
            elif outcome != "SUCCESS" and missed < 3:
                missed += 1
                out.append({"title": f"Target {ph['target']}", "detail": f"{eq}. " + ("Too low: the attack failed." if outcome == "UNDER" else "Too high: corruption cost a heart."),
                            "result": "incorrect",
                            "learn": "Check how far you are from the target before attacking." if outcome == "UNDER"
                            else "Going over the target is penalised, so stop adding once you are close."})
    return out


def _examples_baz(levels, events):
    attempts, _restarts, _tamper = bazaar_params._replay(levels, events)
    done = [a for a in attempts if a["completed"]] or [a for a in attempts if a["days"]]
    if not done:
        return []
    a = done[-1]
    days = a["days"]
    out = []
    best = max(days, key=lambda d: d["report"]["profit"])
    worst = min(days, key=lambda d: d["report"]["profit"])
    out.append({"title": f"Best day: day {best['day']}", "detail": f"Profit {_money(best['report']['profit'])} on sales of {_money(best['report']['revenue'])}.",
                "result": "correct", "learn": "Matching stock to what customers want, at a fair price, makes the most profit."})
    out.append({"title": f"Hardest day: day {worst['day']}", "detail": f"Profit {_money(worst['report']['profit'])}.",
                "result": "correct" if worst["report"]["profit"] >= 0 else "incorrect",
                "learn": "Look at what happened that day (stock-outs, spoiled stock, events) to see what to change."})
    so = [d["day"] for d in days if any(p["stockout"] for p in d["report"]["products"].values())]
    out.append({"title": "Sold-out days", "detail": ("Customers left empty-handed on day(s) " + ", ".join(map(str, so)) + ".") if so else "No day ran out of stock.",
                "result": "incorrect" if len(so) >= 3 else "partly" if so else "correct",
                "learn": "Reading the market report before buying helps you prepare for busy days."})
    spoiled = sum(d["report"]["wastage"] for d in days)
    out.append({"title": "Spoiled stock", "detail": f"Stock worth {_money(spoiled)} spoiled over {len(days)} days.",
                "result": "correct" if spoiled == 0 else "partly" if spoiled < 100_000 else "incorrect",
                "learn": "Milk spoils after one night, so buy only what you expect to sell."})
    if a.get("result"):
        out.append({"title": "Final result", "detail": f"Total profit {_money(a['result']['profit'])} after {len(days)} days.",
                    "result": "info", "learn": "Compare scenarios to see which choices changed your profit."})
    return out


def _examples_news(levels, events):
    attempts, _r, _t = newsroom_params._replay(levels, events)
    if not attempts:
        return []
    a = ([x for x in attempts if x["completed"]] or attempts)[-1]
    out = []
    for n, rec in sorted(a["rounds"].items()):
        if not rec["pub"]:
            continue
        rnd = a["cfg"]["rounds"][n - 1]
        sub = rec["pub"]["sub"]
        ev = news_engine.evaluate(rnd, sub)
        head = next((h for h in rnd["headlines"] if h["id"] == sub.get("headline")), None)
        eth = next((o for o in rnd["ethics"]["options"] if o["id"] == sub.get("ethics")), None)
        bad = ev["unusable_used"]
        score = mean(x for x in (ev["evidence_use"], ev["headline_quality"], ev["ethics"]) if x is not None) if any(
            x is not None for x in (ev["evidence_use"], ev["headline_quality"], ev["ethics"])) else None
        out.append({
            "title": f"Round {n}: {rnd['title']}",
            "detail": (f"Headline chosen: \"{head['text']}\". " if head else "No headline chosen. ") +
                      f"Evidence: {len(sub.get('selected', [])) - len(bad)} good card(s) used" + (f", {len(bad)} unsafe card(s) used" if bad else "") +
                      ". " + (f"Ethical choice: {eth['text']}" if eth else "No ethical choice made."),
            "result": "info" if score is None else "correct" if score >= 80 else "partly" if score >= 50 else "incorrect",
            "learn": rnd["ethics"]["why"]})
    return out


EXAMPLES = {T.TTCS: _examples_tube, T.ALG: _examples_alg, T.BAZ: _examples_baz, T.NEWS: _examples_news}


# ---------------------------------------------------------------- one game
def _game_block(student, game):
    sessions = GameSession.query.filter_by(student_id=student.id, game_id=game.id).all()
    done_sessions = sorted([s for s in sessions if s.status == "COMPLETED"], key=lambda s: s.id)
    if not done_sessions:
        return None, bool(sessions)
    info = T.GAME_INFO[game.game_key]
    latest = _latest_session(student.id, game.id) or done_sessions[-1]

    attempts = (GameAttempt.query.join(GameSession, GameAttempt.session_id == GameSession.id)
                .filter(GameSession.student_id == student.id, GameSession.game_id == game.id, GameAttempt.completed.is_(True)).all())
    levels_done = {a.activity_id for a in attempts}
    total_levels = GameLevel.query.filter_by(game_id=game.id).count()
    diffs = [a.difficulty for a in attempts if a.difficulty]
    reached = max(diffs, key=lambda d: RANK.get(d, 0)) if diffs else None

    events = session_events(latest)
    levels = levels_config(game)

    # "Activities": levels / scenarios for most games; rounds for the newsroom edition.
    if game.game_key == T.NEWS:
        rounds = {(e["metadata"] or {}).get("round") for e in events if e["event_type"] == "PUBLISH"}
        done_n, total_n, unit = len(rounds), len(levels[next(iter(levels))]["rounds"]) if levels else 5, "rounds"
        progress = done_n / max(1, total_n)
    else:
        done_n, total_n, unit = len(levels_done), total_levels, info["activity_word"]
        progress = min(1.0, done_n / max(1, total_n))

    rows = {r.parameter_key: r for r in GameParameterResult.query.filter_by(session_id=latest.id, scoring_version=C.SCORING_VERSION)}
    key_params = []
    for key in T.KEY_PARAMS[game.game_key]:
        r = rows.get(key)
        raw = r.raw_value if r else None
        score = r.normalized_score if r else None
        key_params.append({"key": key, "label": T.label(key), "raw": raw, "display": T.fmt_value(game.game_key, key, raw),
                           "score": score, "band": T.band(score) if score is not None else None})

    rts = [e["response_time"] for e in events if isinstance(e["response_time"], (int, float)) and 0 <= e["response_time"] <= MAX_RT]
    hints = sum(1 for e in events if e["event_type"] == "HINT_USED")
    accuracy = None
    pkey, plabel, invert = T.ACCURACY[game.game_key]
    raw_acc = rows[pkey].raw_value if pkey in rows else None
    if raw_acc is not None:
        # With hints, "accuracy" mostly shows how well the hints worked, so it is flagged and kept out of the average.
        accuracy = {"label": plabel, "value": round(100 - raw_acc if invert else raw_acc, 1), "assisted": hints > 0}
    extras = [{"label": "Hints used", "value": str(hints)}] if game.game_key == T.TTCS else []

    improvement = None
    if len(done_sessions) >= 2:
        prev_raw, last_raw = _raw_by_session(done_sessions[-2]).get(pkey), _raw_by_session(done_sessions[-1]).get(pkey)
        if prev_raw is not None and last_raw is not None:
            prev_v, last_v = (100 - prev_raw, 100 - last_raw) if invert else (prev_raw, last_raw)
            improvement = {"label": plabel, "previous": round(prev_v, 1), "latest": round(last_v, 1), "change": round(last_v - prev_v, 1)}

    scored = [k for k in key_params if k["score"] is not None]
    summary = f"You completed {done_n} of {total_n} {unit}" + (f" and reached {reached.title()} difficulty." if reached else ".")
    if scored:
        best, low = max(scored, key=lambda k: k["score"]), min(scored, key=lambda k: k["score"])
        summary += f" Strongest measure: {best['label']} ({best['score']:.0f}, {best['band']})."
        if low is not best:
            summary += f" Most room to grow: {low['label']} ({low['score']:.0f}, {low['band']})."
    else:
        summary += " There is not enough evidence yet to score the individual measures."
    if hints:
        summary += f" You used {hints} hint{'s' if hints != 1 else ''}; hints lower the reasoning scores, so try a level without them."

    return {
        "game_id": game.game_key, "name": info["name"], "stream": info["stream"], "what": info["what"],
        "sessions_total": len(sessions), "sessions_completed": len(done_sessions),
        "activities_completed": done_n, "activities_total": total_n, "activity_unit": unit, "progress": round(progress, 3),
        "difficulty_reached": reached, "accuracy": accuracy,
        "avg_response_time": round(mean(rts), 2) if rts else None,
        "key_params": key_params, "summary": summary, "improvement": improvement, "extras": extras,
        "examples": EXAMPLES[game.game_key](levels, events)[:8],
        "_rts": rts, "_assessed": _aware(latest.completed_at).isoformat() if latest.completed_at else None,
    }, True


# ---------------------------------------------------------------- the whole report
def build_report_data(student: Student, meta: dict, actor: dict, teacher_comment=None) -> dict:
    """meta: report_code, verification_code, generated_at (ISO). actor: {"role","ref"}."""
    div = student.division
    blocks, started_only = [], []
    for key in T.GAME_ORDER:
        game = Game.query.filter_by(game_key=key).first()
        if not game:
            continue
        block, started = _game_block(student, game)
        if block:
            blocks.append(block)
        elif started:
            started_only.append(T.GAME_INFO[key]["name"])

    all_rts = [r for b in blocks for r in b["_rts"]]
    accs = [b["accuracy"]["value"] for b in blocks if b["accuracy"] and not b["accuracy"].get("assisted")]
    progress_all = sum(b["progress"] for b in blocks) / len(T.GAME_ORDER) * 100
    assessed = [b["_assessed"] for b in blocks if b["_assessed"]]
    for b in blocks:
        b.pop("_rts"), b.pop("_assessed")

    cats = SkillCategory.query.order_by(SkillCategory.id).all()
    scores = {s.skill_id: s for s in SkillScore.query.filter_by(student_id=student.id, scoring_version=C.SCORING_VERSION)}
    skills = []
    for c in cats:
        s = scores.get(c.id)
        score = s.score if s else None
        skills.append({"skill": c.skill_key, "name": c.name, "stream": c.stream, "score": None if score is None else round(score, 1),
                       "band": T.band(score) if score is not None else None, "evidence_count": s.evidence_count if s else 0,
                       "measurable": bool(c.parameter_weights)})
    measured = sorted([s for s in skills if s["score"] is not None], key=lambda s: -s["score"])
    strong = [s for s in measured if s["score"] >= 70][:4]
    growing = [s for s in reversed(measured) if s["score"] < 70][:3]

    from ..models import CareerRecommendation
    names = {s["skill"]: s["name"] for s in skills}
    careers = []
    for rec in (CareerRecommendation.query.filter_by(student_id=student.id, scoring_version=C.SCORING_VERSION)
                .order_by(CareerRecommendation.match_score.desc()).limit(5)):
        e = rec.explanation
        careers.append({"profession": e["profession"], "field": e["field"], "match_score": e["match_score"],
                        "evidence_coverage": e["evidence_coverage"],
                        "contributing": [{"name": names.get(c["skill"], c["skill"]), "score": c["score"]} for c in e["contributing_skills"][:4]],
                        "strengths": [names.get(k, k) for k in e["strengths"]],
                        "to_explore": [names.get(t["skill"], t["skill"]) for t in e["to_explore"]],
                        "activity": T.FIELD_ACTIVITIES.get(e["field"], T.GENERIC_ACTIVITY)})

    interests = [i.interest for i in StudentInterest.query.filter_by(student_id=student.id).order_by(StudentInterest.id)]
    streams_played = [s for s in T.STREAM_ORDER if any(b["stream"] == s for b in blocks)]

    plan = []
    for s in growing:
        act, task = T.SKILL_TIPS[s["skill"]]
        plan.append({"skill": s["name"], "score": s["score"], "activity": act, "task": task})
    unplayed = [T.GAME_INFO[k]["name"] for k in T.GAME_ORDER if k not in {b["game_id"] for b in blocks}]

    generated = datetime.fromisoformat(meta["generated_at"])
    snap = {
        "version": 1,
        "report_code": meta["report_code"], "verification_code": meta["verification_code"],
        "generated_at": meta["generated_at"], "generated_by": actor,
        "assessment_date": (max(assessed)[:10] if assessed else generated.date().isoformat()),
        "student": {"name": student.full_name, "student_id": student.student_code, "grade": div.school_class.grade,
                    "division": div.name, "school": student.school.name, "school_code": student.school.code,
                    "roll_number": student.roll_number, "board": student.education_board},
        "overview": {
            "games_completed": len(blocks), "games_total": len(T.GAME_ORDER),
            "games_started_not_finished": started_only,
            "activities_completed": sum(b["activities_completed"] for b in blocks),
            "avg_response_time": round(mean(all_rts), 2) if all_rts else None,
            "avg_accuracy": round(mean(accs), 1) if accs else None, "accuracy_games": len(accs),
            "progress_pct": round(progress_all, 1), "streams_explored": streams_played,
            "games_by_stream": {s: [b["name"] for b in blocks if b["stream"] == s] for s in T.STREAM_ORDER},
        },
        "games": blocks, "skills": skills, "strong": strong, "growing": growing,
        "careers": careers, "interests": interests,
        "plan": plan, "unplayed_games": unplayed,
        "teacher_comment": teacher_comment,
    }
    snap["integrity"] = integrity_hash(snap)
    return snap


def integrity_hash(snapshot: dict) -> str:
    """SHA-256 of the report data (without the hash itself). Printed on the report and shown by the verify page,
    so a changed copy can be detected."""
    body = {k: v for k, v in snapshot.items() if k != "integrity"}
    return hashlib.sha256(json.dumps(body, sort_keys=True, separators=(",", ":"), default=str).encode("utf8")).hexdigest()
