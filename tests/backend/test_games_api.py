import uuid
from datetime import datetime, timedelta, timezone

from app.extensions import db
from app.game_engine.tube_sorter import solve
from app.models import GameParameterResult, GameplayEvent, GameSession
from app.services.seed_games import seed_games

from conftest import auth, student_payload

KEY = "TEST_TUBE_COLOR_SORTER"
URL = f"/api/games/{KEY}"


def make_student(client, world, roll=1, name="Ritesh Ture"):
    sid = client.post("/api/students/register", json=student_payload(world, roll_number=roll, name=name)).get_json()["student_id"]
    return auth(client, "student", sid, "Student123")


def ev(etype, act="LEVEL-01", rt=None, ts=None, **md):
    return {"event_uid": uuid.uuid4().hex, "event_type": etype, "activity_id": act, "response_time": rt,
            "timestamp": (ts or datetime.now(timezone.utc)).isoformat(), "metadata": md}


def start(client, h):
    return client.post(f"{URL}/start", headers=h).get_json()["session_id"]


def test_catalogue_has_exactly_four_games_and_all_are_playable(client, world):
    seed_games()
    h = make_student(client, world)
    games = client.get("/api/games", headers=h).get_json()
    assert [g["game_id"] for g in games] == [KEY, "SUPER_ALGEBRAWL", "BAZAAR_BOSS", "NEWSROOM_RUSH"]
    assert [g["playable"] for g in games] == [True, True, True, True]


def test_game_detail_serves_levels_without_leaking_solution_length(client, world):
    seed_games()
    h = make_student(client, world)
    d = client.get(URL, headers=h).get_json()
    assert len(d["levels"]) == 10
    assert [l["difficulty"] for l in d["levels"]].count("EASY") == 3
    assert all("optimal_moves" not in l for l in d["levels"])
    assert d["completed_levels"] == []


def test_only_students_can_start_and_unauthenticated_blocked(client, world):
    seed_games()
    th = auth(client, "teacher", world["teacher_id"], "Teach1234")
    assert client.post(f"{URL}/start", headers=th).status_code == 403
    assert client.post(f"{URL}/start").status_code == 401


def test_session_start_and_recovery(client, world):
    seed_games()
    h = make_student(client, world)
    r1 = client.post(f"{URL}/start", headers=h)
    r2 = client.post(f"{URL}/start", headers=h)
    assert r1.status_code == 201 and r2.status_code == 200
    assert r2.get_json()["resumed"] and r1.get_json()["session_id"] == r2.get_json()["session_id"]
    # an old session is not resumed
    s = GameSession.query.one()
    s.started_at = datetime.now(timezone.utc) - timedelta(hours=13)
    db.session.commit()
    assert client.post(f"{URL}/start", headers=h).get_json()["resumed"] is False


def test_events_are_stored_and_idempotent(client, world):
    seed_games()
    h = make_student(client, world)
    sid = start(client, h)
    batch = [ev("LEVEL_START"), ev("POUR", rt=2.5, source=0, destination=4)]
    assert client.post(f"{URL}/events", json={"session_id": sid, "events": batch}, headers=h).get_json()["accepted"] == 2
    assert client.post(f"{URL}/events", json={"session_id": sid, "events": batch}, headers=h).get_json()["accepted"] == 0
    row = GameplayEvent.query.filter_by(event_type="POUR").one()
    assert row.response_time == 2.5 and row.difficulty == "EASY" and row.event_metadata["destination"] == 4


def test_event_validation(client, world):
    seed_games()
    h = make_student(client, world)
    sid = start(client, h)
    post = lambda events, s=sid: client.post(f"{URL}/events", json={"session_id": s, "events": events}, headers=h)
    assert post([ev("HACK")]).status_code == 400
    assert post([ev("POUR", act="LEVEL-99")]).status_code == 400
    assert post([]).status_code == 400
    assert post([dict(ev("POUR"), timestamp="nope")]).status_code == 400
    assert post([ev("POUR")], s="SESSION-NOPE").status_code == 400
    assert post([ev("POUR") for _ in range(201)]).status_code == 400


def test_student_cannot_write_into_another_students_session(client, world):
    seed_games()
    a = make_student(client, world, roll=1)
    b = make_student(client, world, roll=2, name="Sneha")
    sid = start(client, a)
    r = client.post(f"{URL}/events", json={"session_id": sid, "events": [ev("LEVEL_START")]}, headers=b)
    assert r.status_code == 400
    assert GameplayEvent.query.count() == 0
    assert client.post(f"{URL}/complete", json={"session_id": sid}, headers=b).status_code == 400


def test_full_play_complete_stores_20_parameters_and_progress(client, world):
    seed_games()
    h = make_student(client, world)
    sid = start(client, h)
    level = client.get(URL, headers=h).get_json()["levels"][0]
    t = datetime.now(timezone.utc)
    events = [ev("LEVEL_START", ts=t)]
    for i, (s, d) in enumerate(solve(level["tubes"])["moves"], start=1):
        events.append(ev("POUR", rt=2.0, ts=t + timedelta(seconds=3 * i), source=s, destination=d))
    events.append(ev("LEVEL_COMPLETE", ts=t + timedelta(seconds=90), duration_s=60))
    assert client.post(f"{URL}/events", json={"session_id": sid, "events": events}, headers=h).status_code == 201

    r = client.post(f"{URL}/complete", json={"session_id": sid}, headers=h).get_json()
    assert len(r["parameters"]) == 20 and r["levels_completed"] == 1
    assert r["parameters"]["step_efficiency"] == {"raw": 100.0, "sufficient_data": True}
    assert r["parameters"]["working_memory"] == {"raw": None, "sufficient_data": False}  # "Not enough data"
    rows = GameParameterResult.query.filter_by(scoring_version="raw-v1").all()
    assert len(rows) == 20 and all(x.normalized_score is None for x in rows)   # raw rows hold no scores
    assert GameParameterResult.query.filter_by(scoring_version="v1").count() == 20
    assert GameSession.query.one().status == "COMPLETED"

    # recompute is idempotent (replaces rows, never duplicates)
    client.post(f"{URL}/complete", json={"session_id": sid}, headers=h)
    assert GameParameterResult.query.filter_by(scoring_version="raw-v1").count() == 20
    assert GameParameterResult.query.filter_by(scoring_version="v1").count() == 20

    # progress is remembered for the next session
    assert client.get(URL, headers=h).get_json()["completed_levels"] == ["LEVEL-01"]
    assert client.post(f"{URL}/start", headers=h).get_json()["completed_levels"] == ["LEVEL-01"]


def test_hint_returns_a_legal_move_that_makes_progress(client, world):
    seed_games()
    h = make_student(client, world)
    tubes = client.get(URL, headers=h).get_json()["levels"][0]["tubes"]
    r = client.post(f"{URL}/hint", json={"tubes": tubes}, headers=h).get_json()
    full = solve(tubes)["moves"]
    assert (r["move"]["source"], r["move"]["destination"]) == tuple(full[0]) and r["remaining"] == len(full)
    assert client.post(f"{URL}/hint", json={"tubes": "x"}, headers=h).status_code == 400


def test_stream_exploration_is_recorded(client, world):
    from app.models import StudentInterest
    seed_games()
    h = make_student(client, world)
    start(client, h)
    assert StudentInterest.query.one().interest == "Science games explored"
