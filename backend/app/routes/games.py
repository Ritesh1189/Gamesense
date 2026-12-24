"""Game catalogue, sessions and telemetry ingestion.

<game_id> in URLs is the game key (e.g. TEST_TUBE_COLOR_SORTER).
"""
import secrets
from datetime import datetime, timedelta, timezone

from flask import Blueprint, jsonify, request
from flask_jwt_extended import get_jwt_identity

from ..authentication.guards import roles_required
from ..extensions import db
from ..game_engine import algebrawl
from ..game_engine.tube_sorter import solve
from ..models import (Game, GameAttempt, GameLevel, GameParameterResult, GameSession,
                      GameplayEvent, StudentInterest)
from ..services.game_registry import ALG, REGISTRY, TTCS
from ..validation.rules import ValidationError

bp = Blueprint("games", __name__, url_prefix="/api/games")

RAW_VERSION = "raw-v1"          # raw parameters only; normalisation arrives with the scoring engine
RESUME_WINDOW = timedelta(hours=12)
MAX_BATCH = 200


@bp.errorhandler(ValidationError)
def _bad(e):
    return jsonify(error="validation", errors=e.errors), 400


def _game(key) -> Game:
    g = Game.query.filter_by(game_key=key).first()
    if not g:
        raise ValidationError({"game": "unknown game"})
    return g


def _student_id() -> int:
    return int(get_jwt_identity())


def _completed_levels(student_id, game_id):
    rows = (db.session.query(GameplayEvent.activity_id)
            .filter_by(student_id=student_id, game_id=game_id, event_type="LEVEL_COMPLETE").distinct().all())
    return sorted(r[0] for r in rows)


@bp.get("")
@roles_required("student", "teacher", "admin")
def list_games():
    return jsonify([{"game_id": g.game_key, "name": g.name, "stream": g.stream,
                     "description": g.description, "playable": g.is_active}
                    for g in Game.query.order_by(Game.id).all()])


@bp.get("/<game_id>")
@roles_required("student", "teacher", "admin")
def game_detail(game_id):
    g = _game(game_id)
    levels = GameLevel.query.filter_by(game_id=g.id).order_by(GameLevel.level_key).all()
    out = {"game_id": g.game_key, "name": g.name, "stream": g.stream, "playable": g.is_active,
           # The reference solution length stays server-side: the client never needs it.
           "levels": [{"level_key": l.level_key, "difficulty": l.difficulty,
                       **REGISTRY[g.game_key]["public_level"](l)} for l in levels]}
    from flask_jwt_extended import get_jwt
    if get_jwt()["role"] == "student":
        out["completed_levels"] = _completed_levels(_student_id(), g.id)
    return jsonify(out)


@bp.post("/<game_id>/start")
@roles_required("student")
def start(game_id):
    g = _game(game_id)
    if not g.is_active:
        return jsonify(error="this game is not available yet"), 409
    sid = _student_id()
    cutoff = datetime.now(timezone.utc) - RESUME_WINDOW
    session = (GameSession.query.filter_by(student_id=sid, game_id=g.id, status="IN_PROGRESS")
               .filter(GameSession.started_at >= cutoff).order_by(GameSession.id.desc()).first())
    resumed = session is not None
    if not resumed:
        session = GameSession(session_code=f"SESSION-{secrets.token_hex(6).upper()}", student_id=sid, game_id=g.id)
        db.session.add(session)
        # Record which streams a student explores so career exploration isn't limited to one choice.
        label = f"{g.stream.title()} games explored"
        if not StudentInterest.query.filter_by(student_id=sid, interest=label).first():
            db.session.add(StudentInterest(student_id=sid, interest=label, source="STREAM_EXPLORED"))
        db.session.commit()
    return jsonify(session_id=session.session_code, resumed=resumed,
                   completed_levels=_completed_levels(sid, g.id)), 200 if resumed else 201


def _own_session(g, code) -> GameSession:
    s = GameSession.query.filter_by(session_code=code, student_id=_student_id(), game_id=g.id).first()
    if not s:
        raise ValidationError({"session_id": "unknown session"})
    return s


def _parse_ts(v):
    try:
        ts = datetime.fromisoformat(str(v).replace("Z", "+00:00"))
    except ValueError:
        raise ValidationError({"timestamp": "ISO-8601 required"})
    return ts if ts.tzinfo else ts.replace(tzinfo=timezone.utc)


@bp.post("/<game_id>/events")
@roles_required("student")
def ingest_events(game_id):
    g = _game(game_id)
    body = request.get_json(silent=True) or {}
    s = _own_session(g, body.get("session_id"))
    if s.status != "IN_PROGRESS":
        return jsonify(error="session is closed"), 409
    events = body.get("events")
    if not isinstance(events, list) or not events or len(events) > MAX_BATCH:
        raise ValidationError({"events": f"1-{MAX_BATCH} events required"})

    levels = {l.level_key: l.difficulty for l in GameLevel.query.filter_by(game_id=g.id)}
    allowed_events = REGISTRY[g.game_key]["events"]
    existing = {u for (u,) in db.session.query(GameplayEvent.event_uid)
                .filter(GameplayEvent.event_uid.in_([str(e.get("event_uid")) for e in events]))}
    accepted = 0
    for e in events:
        uid, etype = str(e.get("event_uid") or ""), e.get("event_type")
        if not uid or len(uid) > 40 or etype not in allowed_events:
            raise ValidationError({"events": "each event needs event_uid and a known event_type"})
        if uid in existing:
            continue  # idempotent: a retried batch must not double-count
        act = e.get("activity_id")
        if act is not None and act not in levels:
            raise ValidationError({"activity_id": f"unknown level {act}"})
        rt = e.get("response_time")
        rt = float(rt) if isinstance(rt, (int, float)) and not isinstance(rt, bool) and 0 <= rt < 3600 else None
        md = e.get("metadata") if isinstance(e.get("metadata"), dict) else {}
        db.session.add(GameplayEvent(
            event_uid=uid, student_id=s.student_id, game_id=g.id, session_id=s.id, event_type=etype,
            activity_id=act, selected_action=str(e.get("selected_action"))[:200] if e.get("selected_action") else None,
            is_correct=e.get("is_correct") if isinstance(e.get("is_correct"), bool) else None,
            response_time=rt, difficulty=levels.get(act), client_timestamp=_parse_ts(e.get("timestamp")),
            event_metadata=md))
        existing.add(uid)
        accepted += 1
    db.session.commit()
    return jsonify(accepted=accepted), 201


def _alg_hint(g):
    """Super Algebrawl hint: ONE next card from the student's current partial chain, never the full answer.
    Body: {level: <level_key>, wave, phase, start: unit|null, steps: [{op, unit}]}."""
    b = request.get_json(silent=True) or {}
    lvl = GameLevel.query.filter_by(game_id=g.id, level_key=b.get("level")).first()
    if not lvl:
        raise ValidationError({"level": "unknown level"})
    w, p = b.get("wave"), b.get("phase")
    try:
        if not all(isinstance(x, int) and not isinstance(x, bool) and x >= 0 for x in (w, p)):
            raise TypeError
        ph = lvl.config["waves"][w]["phases"][p]
    except (IndexError, KeyError, TypeError):
        raise ValidationError({"battle": "unknown battle"})
    steps = b.get("steps") if isinstance(b.get("steps"), list) else []
    values = [u["value"] for u in ph["squad"]]
    try:
        h = algebrawl.next_hint(values, lvl.config["allowed_ops"], ph["target"], b.get("start"), steps)
    except (ValueError, AttributeError, KeyError, TypeError):
        raise ValidationError({"steps": "invalid chain"})
    return jsonify(hint=h)


@bp.post("/<game_id>/hint")
@roles_required("student")
def hint(game_id):
    """Next move on a shortest path from the board the student currently has."""
    g = _game(game_id)
    if g.game_key == ALG:
        return _alg_hint(g)
    if g.game_key != TTCS:
        raise ValidationError({"game": "hints not supported"})
    tubes = (request.get_json(silent=True) or {}).get("tubes")
    ok = (isinstance(tubes, list) and 2 <= len(tubes) <= 12 and
          all(isinstance(t, list) and len(t) <= 4 and all(isinstance(c, int) and 0 <= c < 12 for c in t)
              for t in tubes))
    if not ok:
        raise ValidationError({"tubes": "invalid board"})
    res = solve(tubes, node_cap=150_000)
    if not res["moves"]:
        return jsonify(move=None, solvable=res["solvable"]), 200
    src, dst = res["moves"][0]
    return jsonify(move={"source": src, "destination": dst}, remaining=len(res["moves"]))


@bp.post("/<game_id>/complete")
@roles_required("student")
def complete(game_id):
    g = _game(game_id)
    s = _own_session(g, (request.get_json(silent=True) or {}).get("session_id"))
    spec = REGISTRY.get(g.game_key)
    if not spec:
        raise ValidationError({"game": "analysis not supported"})

    rows = (GameplayEvent.query.filter_by(session_id=s.id)
            .order_by(GameplayEvent.client_timestamp, GameplayEvent.id).all())
    events = [{"event_type": r.event_type, "activity_id": r.activity_id, "response_time": r.response_time,
               "timestamp": r.client_timestamp if r.client_timestamp.tzinfo else r.client_timestamp.replace(tzinfo=timezone.utc),
               "metadata": r.event_metadata or {}} for r in rows]
    levels = {l.level_key: {**l.config, "difficulty": l.difficulty}
              for l in GameLevel.query.filter_by(game_id=g.id)}
    params, summaries, meta = spec["extract"](levels, events)

    # Recomputable: results for this scoring version are replaced, raw events are never touched.
    GameParameterResult.query.filter_by(session_id=s.id, scoring_version=RAW_VERSION).delete()
    GameAttempt.query.filter_by(session_id=s.id).delete()
    counts = {}
    for a in summaries:
        counts[a["activity_id"]] = counts.get(a["activity_id"], 0) + 1
        db.session.add(GameAttempt(session_id=s.id, activity_id=a["activity_id"], attempt_no=counts[a["activity_id"]],
                                   difficulty=a["difficulty"], completed=a["completed"], score=None))
    for key in spec["keys"]:
        v = params[key]
        db.session.add(GameParameterResult(session_id=s.id, parameter_key=key, raw_value=v,
                                           normalized_score=None, sufficient_data=v is not None,
                                           scoring_version=RAW_VERSION))
    if s.status == "IN_PROGRESS":
        s.status, s.completed_at = "COMPLETED", datetime.now(timezone.utc)
    db.session.commit()
    from ..scoring.engine import rescore_student
    rescore_student(s.student_id)  # refresh skills + career suggestions from the new evidence
    return jsonify(session_id=s.session_code, levels_completed=len({a["activity_id"] for a in summaries if a["completed"]}),
                   parameters={k: {"raw": params[k], "sufficient_data": params[k] is not None} for k in spec["keys"]},
                   integrity=meta)
