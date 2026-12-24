import uuid
from datetime import datetime, timezone

from app.services.seed_games import seed_games
from app.services.seed_scoring import seed_scoring

from conftest import auth, student_payload

ALG = "SUPER_ALGEBRAWL"


def register(client, world, **over):
    body = {"school_code": "DYP", "name": "Meera Joshi",
            "email": "meera@x.com", "password": "Teach9999"}
    body.update(over)
    return client.post("/api/teachers/register", json=body)


def test_teacher_registers_logs_in_and_joins_a_class(client, world):
    r = register(client, world, class_codes=[world["invite"]])
    assert r.status_code == 201
    tid = r.get_json()["teacher_id"]
    assert tid == "DYP-TEA-002" and r.get_json()["classes_joined"]
    h = auth(client, "teacher", tid, "Teach9999")
    assert [c["division_id"] for c in client.get("/api/teachers/classes", headers=h).get_json()] == [world["division_id"]]
    # a teacher registered without classes can join later with the class invitation code; twice is refused
    t2 = register(client, world, email="b@x.com").get_json()["teacher_id"]
    h2 = auth(client, "teacher", t2, "Teach9999")
    assert client.get("/api/teachers/classes", headers=h2).get_json() == []
    assert client.post("/api/teachers/classes/join", json={"invite_code": "nope"}, headers=h2).status_code == 404
    assert client.post("/api/teachers/classes/join", json={"invite_code": world["invite"].lower()}, headers=h2).status_code == 201
    assert client.post("/api/teachers/classes/join", json={"invite_code": world["invite"]}, headers=h2).status_code == 409


def test_registration_validates_input_and_the_school(client, world):
    assert register(client, world, school_code="NOPE").status_code == 404
    assert register(client, world, password="short").status_code == 400
    assert register(client, world, email="not-an-email").status_code == 400
    assert register(client, world, name="").status_code == 400
    assert register(client, world).status_code == 201
    assert register(client, world, email="MEERA@x.com").status_code == 409          # same email at the same school
    # without a class a new teacher sees no students until they join one by invitation code
    h = auth(client, "teacher", "DYP-TEA-002", "Teach9999")
    assert client.get("/api/teachers/overview", headers=h).get_json()["students"] == []


def test_overview_and_student_detail_show_progress_only_for_own_students(client, world):
    seed_games(); seed_scoring()
    sid = client.post("/api/students/register", json=student_payload(world)).get_json()["student_id"]
    client.post("/api/students/register", json=student_payload(world, name="Second Kid", roll_number=2))
    s = auth(client, "student", sid, "Student123")
    mine = auth(client, "teacher", world["teacher_id"], "Teach1234")

    ov = client.get("/api/teachers/overview", headers=mine).get_json()
    assert ov["totals"]["students"] == 2 and ov["totals"]["not_started"] == 2
    assert {r["student_id"] for r in ov["students"]} == {sid, "DYP-STU-0002"}

    # one student plays a little: it shows up as progress
    session = client.post(f"/api/games/{ALG}/start", headers=s).get_json()["session_id"]
    ev = {"event_uid": uuid.uuid4().hex, "event_type": "HINT_USED", "activity_id": "LEVEL-01",
          "timestamp": datetime.now(timezone.utc).isoformat(), "metadata": {}}
    client.post(f"/api/games/{ALG}/events", json={"session_id": session, "events": [ev]}, headers=s)
    ov = client.get("/api/teachers/overview", headers=mine).get_json()
    row = next(r for r in ov["students"] if r["student_id"] == sid)
    assert ov["totals"]["started"] == 1 and row["sessions"] == 1 and row["games_played"] == 1 and row["hints_used"] == 1

    d = client.get(f"/api/teachers/students/{sid}", headers=mine).get_json()
    assert d["student"]["name"] == "Ritesh Ture" and d["student"]["class"] == 10
    assert d["history"][0]["game_id"] == ALG and d["history"][0]["status"] == "IN_PROGRESS" and d["history"][0]["hints"] == 1
    assert d["skills"] and "password" not in str(d).lower()

    # another teacher (no classes), a student, and anonymous callers see nothing
    other = auth(client, "teacher", register(client, world).get_json()["teacher_id"], "Teach9999")
    assert client.get("/api/teachers/overview", headers=other).get_json()["students"] == []
    assert client.get(f"/api/teachers/students/{sid}", headers=other).status_code == 404
    assert client.get("/api/teachers/overview", headers=s).status_code == 403
    assert client.get(f"/api/teachers/students/{sid}", headers=s).status_code == 403
    assert client.get("/api/teachers/overview").status_code == 401
    assert client.get("/api/teachers/students/DYP-STU-9999", headers=mine).status_code == 404
