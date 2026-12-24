"""Scoring engine: raw parameters -> normalised parameters -> skill scores -> career matches.

Pure functions first (easy to test), database orchestration at the bottom. Raw telemetry and
raw parameters are never modified, so everything here can be re-run when rules change.
"""
from ..career_matching.matcher import match_professions
from ..extensions import db
from ..models import (CareerRecommendation, Game, GameAttempt, GameParameterResult, GameSession,
                      GameplayEvent, Profession, SkillCategory, SkillScore)
from . import config as C

NOT_ENOUGH = "Not enough data"
RANK = {"EASY": 1, "MEDIUM": 2, "HARD": 3}


# ---------------------------------------------------------------- pure functions
def hint_factor(hints, completed_levels):
    """Multiplier (HINT_FLOOR..1) applied to reasoning skills when hints were used."""
    if not completed_levels:
        return 1.0
    return max(C.HINT_FLOOR, 1 - C.HINT_PENALTY * hints / completed_levels)


def normalise_parameters(game_key, raw, completed, max_difficulty):
    """
    raw: {parameter: raw value or None}. Returns {parameter: {raw, normalized, kind, status}}
    where status is "scored", "informational" or "not_enough_data".
    A session with too few completed levels is not scored at all.
    """
    rules = C.GAME_RULES[game_key]
    out = {}
    scoreable = completed >= C.MIN_COMPLETED_LEVELS
    keys = C.CONTEXT_KEYS[game_key]
    opt = raw.get(keys["optimal"])
    mean_optimal = (opt / completed) if completed and opt else None
    ctx = {"completed": completed, "mean_optimal": mean_optimal, "total_moves": raw.get(keys["actions"]), "raw": raw}
    cap = C.DIFFICULTY_CAP.get(max_difficulty, min(C.DIFFICULTY_CAP.values()))
    for key, (kind, fn) in rules.items():
        v = raw.get(key)
        if kind == "informational":
            out[key] = {"raw": v, "normalized": None, "kind": kind, "status": "informational" if v is not None else "not_enough_data"}
            continue
        score = fn(v, ctx) if (scoreable and v is not None) else None
        if score is not None:
            score = round(min(score, cap), 1)  # easy-only play cannot look like top ability
        out[key] = {"raw": v, "normalized": score, "kind": kind,
                    "status": "scored" if score is not None else "not_enough_data"}
    return out


def compute_skills(param_scores, skill_weights, hint_mult=1.0, active_games=None):
    """
    param_scores: {"GAME.param": 0-100}   (only scored parameters)
    skill_weights: {skill_key: {"GAME.param": weight}}
    -> {skill_key: {"score": float|None, "evidence_count": int, "coverage": pct}}
    A skill needs MIN_EVIDENCE_COVERAGE of its weight backed by data, else score is None.
    active_games: games the student has played. Only those games' weights count toward the
    requirement, so playing one game never penalises a skill that another game also feeds.
    None means "count every game".
    """
    out = {}
    for skill, all_weights in skill_weights.items():
        weights = all_weights if active_games is None else {
            k: w for k, w in all_weights.items() if k.split(".")[0] in active_games}
        total = sum(weights.values())
        used = {k: w for k, w in weights.items() if param_scores.get(k) is not None}
        used_w = sum(used.values())
        if not total or used_w / total < C.MIN_EVIDENCE_COVERAGE:
            out[skill] = {"score": None, "evidence_count": len(used), "coverage": round(used_w / total * 100) if total else 0}
            continue
        score = sum(w * param_scores[k] for k, w in used.items()) / used_w
        if skill in C.HINT_SENSITIVE_SKILLS:
            score *= hint_mult
        out[skill] = {"score": round(score, 1), "evidence_count": len(used), "coverage": round(used_w / total * 100)}
    return out


# ---------------------------------------------------------------- database orchestration
def _latest_session(student_id, game_id):
    """Most recent finished session that completed at least one level (else the latest finished one)."""
    sessions = (GameSession.query.filter_by(student_id=student_id, game_id=game_id, status="COMPLETED")
                .order_by(GameSession.completed_at.desc(), GameSession.id.desc()).all())
    for s in sessions:
        if GameAttempt.query.filter_by(session_id=s.id, completed=True).count():
            return s
    return sessions[0] if sessions else None


def _score_session(game, session):
    raw_rows = GameParameterResult.query.filter_by(session_id=session.id, scoring_version=C.RAW_VERSION).all()
    if not raw_rows:
        return None
    raw = {r.parameter_key: r.raw_value for r in raw_rows}
    done = GameAttempt.query.filter_by(session_id=session.id, completed=True).all()
    levels = {a.activity_id for a in done}
    max_diff = max((a.difficulty for a in done), key=lambda d: RANK.get(d, 0), default=None)
    hints = GameplayEvent.query.filter_by(session_id=session.id, event_type="HINT_USED").count()
    params = normalise_parameters(game.game_key, raw, len(levels), max_diff)

    GameParameterResult.query.filter_by(session_id=session.id, scoring_version=C.SCORING_VERSION).delete()
    for k, p in params.items():
        db.session.add(GameParameterResult(session_id=session.id, parameter_key=k, raw_value=p["raw"],
                                           normalized_score=p["normalized"], sufficient_data=p["raw"] is not None,
                                           scoring_version=C.SCORING_VERSION))
    return {"params": params, "levels_completed": len(levels), "hints": hints, "max_difficulty": max_diff}


def rescore_student(student_id):
    """Recompute parameter scores, skill scores and career recommendations for one student."""
    param_scores, hints, levels, played = {}, 0, 0, set()
    for game in Game.query.all():
        if game.game_key not in C.GAME_RULES:
            continue  # analysis for that game is not built yet
        session = _latest_session(student_id, game.id)
        res = _score_session(game, session) if session else None
        if not res:
            continue
        hints += res["hints"]
        levels += res["levels_completed"]
        played.add(game.game_key)
        for k, p in res["params"].items():
            if p["normalized"] is not None:
                param_scores[f"{game.game_key}.{k}"] = p["normalized"]

    cats = SkillCategory.query.order_by(SkillCategory.id).all()
    skills = compute_skills(param_scores, {c.skill_key: c.parameter_weights for c in cats}, hint_factor(hints, levels), played)

    SkillScore.query.filter_by(student_id=student_id, scoring_version=C.SCORING_VERSION).delete()
    for c in cats:
        s = skills[c.skill_key]
        db.session.add(SkillScore(student_id=student_id, skill_id=c.id, score=s["score"],
                                  evidence_count=s["evidence_count"], scoring_version=C.SCORING_VERSION))

    profs = [{"name": p.name, "field": p.field,
              "weights": {w.skill_id: w.weight for w in p.skill_weights}} for p in Profession.query.all()]
    by_id = {c.id: c.skill_key for c in cats}
    for p in profs:
        p["weights"] = {by_id[i]: w for i, w in p["weights"].items()}
    matches = match_professions({k: v["score"] for k, v in skills.items()}, profs,
                                {c.skill_key: c.stream for c in cats})
    ids = {p.name: p.id for p in Profession.query.all()}
    CareerRecommendation.query.filter_by(student_id=student_id, scoring_version=C.SCORING_VERSION).delete()
    for m in matches:
        db.session.add(CareerRecommendation(student_id=student_id, profession_id=ids[m["profession"]],
                                            match_score=m["match_score"], explanation=m,
                                            scoring_version=C.SCORING_VERSION))
    db.session.commit()
    return skills, matches
