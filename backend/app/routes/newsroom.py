"""Newsroom Rush server-authoritative actions.

Unlike the other games, the browser never holds the answer tags. These endpoints let the server:
* start a round's clock (so the deadline is measured on the server, not trusted from the browser),
* reveal a card's source check only when the student investigates it,
* release the late tip only once enough of the round's time has really passed,
* review a draft ("editor's notes") and publish (full feedback after publishing).
Each action is also written to the telemetry log (gameplay_events) so the analytics can replay it.
"""
import uuid
from datetime import datetime, timezone

from flask import Blueprint, jsonify, request
from flask_jwt_extended import get_jwt_identity

from ..authentication.guards import roles_required
from ..extensions import db
from ..game_engine import newsroom as N
from ..models import Game, GameLevel, GameSession, GameplayEvent
from ..validation.rules import ValidationError

KEY = "NEWSROOM_RUSH"
ACT = "LEVEL-01"
bp = Blueprint("newsroom", __name__, url_prefix=f"/api/games/{KEY}")


@bp.errorhandler(ValidationError)
def _bad(e):
    return jsonify(error="validation", errors=e.errors), 400


def _ts(body):
    """Client clock for ordering (so server-written and browser-written events interleave correctly)."""
    raw = body.get("timestamp")
    if raw:
        try:
            ts = datetime.fromisoformat(str(raw).replace("Z", "+00:00"))
            return ts if ts.tzinfo else ts.replace(tzinfo=timezone.utc)
        except ValueError:
            raise ValidationError({"timestamp": "ISO-8601 required"})
    return datetime.now(timezone.utc)


def _aware(dt):
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def _context(body):
    game = Game.query.filter_by(game_key=KEY).first()
    session = GameSession.query.filter_by(session_code=body.get("session_id"), student_id=int(get_jwt_identity()),
                                          game_id=game.id).first() if game else None
    if not session:
        raise ValidationError({"session_id": "unknown session"})
    if session.status != "IN_PROGRESS":
        raise ValidationError({"session_id": "session is closed"})
    level = GameLevel.query.filter_by(game_id=game.id, level_key=ACT).one()
    n = body.get("round")
    if not isinstance(n, int) or isinstance(n, bool) or not 1 <= n <= len(level.config["rounds"]):
        raise ValidationError({"round": "unknown round"})
    return game, session, level, level.config["rounds"][n - 1], n


def _record(game, session, level, etype, n, md, ts, rt=None):
    db.session.add(GameplayEvent(
        event_uid=uuid.uuid4().hex, student_id=session.student_id, game_id=game.id, session_id=session.id,
        event_type=etype, activity_id=ACT, response_time=rt, difficulty=level.difficulty,
        client_timestamp=ts, event_metadata={"round": n, **md}))


def _events(session, etype, n):
    return [e for e in GameplayEvent.query.filter_by(session_id=session.id, event_type=etype)
            .order_by(GameplayEvent.id) if (e.event_metadata or {}).get("round") == n]


def _open_round_start(session, n):
    """The ROUND_START of the round's current attempt: the latest one not followed by a PUBLISH."""
    starts, pubs = _events(session, "ROUND_START", n), _events(session, "PUBLISH", n)
    if not starts:
        return None
    last = starts[-1]
    return None if any(p.id > last.id for p in pubs) else last


def _elapsed(start):
    return (datetime.now(timezone.utc) - _aware(start.server_timestamp)).total_seconds()


@bp.post("/start-round")
@roles_required("student")
def start_round():
    body = request.get_json(silent=True) or {}
    game, session, level, rnd, n = _context(body)
    start = _open_round_start(session, n)
    if start is None:                      # idempotent: a second call never restarts the clock
        _record(game, session, level, "ROUND_START", n, {}, _ts(body))
        db.session.commit()
        elapsed = 0.0
    else:
        elapsed = _elapsed(start)
    return jsonify(round=n, time_limit_s=rnd["time_limit_s"], elapsed_s=round(elapsed, 1))


@bp.post("/investigate")
@roles_required("student")
def investigate():
    body = request.get_json(silent=True) or {}
    game, session, level, rnd, n = _context(body)
    cards = {c["id"]: c for c in rnd["cards"]}
    cid = body.get("card")
    late = rnd.get("late")
    if late and cid == late["id"]:
        start = _open_round_start(session, n)
        released = start is not None and any(e.id > start.id for e in _events(session, "LATE_CARD_SHOWN", n))
        if not released:
            raise ValidationError({"card": "that card has not arrived yet"})
        cards[late["id"]] = late
    if cid not in cards:
        raise ValidationError({"card": "unknown card"})
    rt = body.get("response_time")
    rt = float(rt) if isinstance(rt, (int, float)) and not isinstance(rt, bool) and 0 <= rt < 3600 else None
    _record(game, session, level, "INVESTIGATE", n, {"card": cid}, _ts(body), rt)
    db.session.commit()
    return jsonify(card=cid, check=cards[cid]["check"])


@bp.post("/late")
@roles_required("student")
def late_tip():
    body = request.get_json(silent=True) or {}
    game, session, level, rnd, n = _context(body)
    late = rnd.get("late")
    start = _open_round_start(session, n)
    if not late or start is None:
        return jsonify(late=None)
    due = N.LATE_AT * rnd["time_limit_s"]
    elapsed = _elapsed(start)
    if elapsed < due:
        return jsonify(late=None, ready_in_s=round(due - elapsed, 1))
    if not any(e.id > start.id for e in _events(session, "LATE_CARD_SHOWN", n)):
        _record(game, session, level, "LATE_CARD_SHOWN", n, {"card": late["id"]}, _ts(body))
        db.session.commit()
    return jsonify(late=N.public_card(late))


def _submission(raw):
    ok = isinstance(raw, dict)
    ids = lambda v: isinstance(v, list) and len(v) <= 12 and all(isinstance(x, str) and len(x) <= 8 for x in v)
    if not ok or not ids(raw.get("selected", [])) or not ids(raw.get("rejected", [])) or any(
            raw.get(k) is not None and not (isinstance(raw.get(k), str) and len(raw[k]) <= 8) for k in ("headline", "lead", "ethics")):
        raise ValidationError({"submission": "selected/rejected id lists and headline/lead/ethics ids required"})
    return {"selected": list(raw.get("selected", [])), "rejected": list(raw.get("rejected", [])),
            "headline": raw.get("headline"), "lead": raw.get("lead"), "ethics": raw.get("ethics")}


@bp.post("/review")
@roles_required("student")
def review():
    """final=false: editor's notes on a draft. final=true: publish and get the full explanation."""
    body = request.get_json(silent=True) or {}
    game, session, level, rnd, n = _context(body)
    sub = _submission(body.get("submission"))
    final = body.get("final") is True
    start = _open_round_start(session, n)
    if start is None:
        return jsonify(error="start the round first (or it was already published)"), 409
    elapsed = _elapsed(start)
    timed_out = elapsed > rnd["time_limit_s"] + N.TIMEOUT_GRACE_S
    md = {"submission": sub, "elapsed_s": round(elapsed, 2), "timed_out": timed_out}
    _record(game, session, level, "PUBLISH" if final else "DRAFT_SUBMIT", n, md, _ts(body))
    db.session.commit()
    if final:
        return jsonify(published=True, elapsed_s=round(elapsed, 1), timed_out=timed_out,
                       feedback=N.full_feedback(rnd, sub))
    return jsonify(published=False, elapsed_s=round(elapsed, 1), timed_out=timed_out, notes=N.draft_notes(rnd, sub))
