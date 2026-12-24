import uuid
from datetime import datetime, timedelta, timezone

from app.extensions import db
from app.game_engine.tube_sorter import solve
from app.models import CareerRecommendation, GameParameterResult, SkillScore
from app.services.seed_games import seed_games
from app.services.seed_scoring import seed_scoring

from conftest import auth, student_payload

KEY = "TEST_TUBE_COLOR_SORTER"
URL = f"/api/games/{KEY}"


def setup_data():
    seed_games()
    seed_scoring()


def make_student(client, world, roll=1, name="Ritesh Ture"):
    sid = client.post("/api/students/register", json=student_payload(world, roll_number=roll, name=name)).get_json()["student_id"]
    return sid, auth(client, "student", sid, "Student123")


def play(client, h, n_levels, hints=0, rt=3.0, probes=3):
    """Solve the first n levels optimally through the real API, then complete the session."""
    sid = client.post(f"{URL}/start", headers=h).get_json()["session_id"]
    levels = client.get(URL, headers=h).get_json()["levels"][:n_levels]
    t = datetime.now(timezone.utc)
    events, tick = [], 0

    def ev(etype, act, **kw):
        nonlocal tick
        tick += 1
        md = kw.pop("md", {})
        events.append({"event_uid": uuid.uuid4().hex, "event_type": etype, "activity_id": act,
                       "timestamp": (t + timedelta(seconds=tick * 4)).isoformat(), "metadata": md, **kw})

    for lvl in levels:
        act = lvl["level_key"]
        ev("LEVEL_START", act)
        for _ in range(hints):
            ev("HINT_USED", act)
        for s, d in solve(lvl["tubes"])["moves"]:
            ev("POUR", act, response_time=rt, md={"source": s, "destination": d})
        ev("LEVEL_COMPLETE", act, md={"duration_s": 40})
    for _ in range(probes):  # memory checks answered correctly (server recomputes correctness)
        lvl = levels[0]
        ev("MEMORY_PROBE", lvl["level_key"], md={"tube": 0, "chosen_colour": lvl["tubes"][0][0]})
    for i in range(0, len(events), 200):
        assert client.post(f"{URL}/events", json={"session_id": sid, "events": events[i:i + 200]}, headers=h).status_code == 201
    return client.post(f"{URL}/complete", json={"session_id": sid}, headers=h)


def skills_of(client, code, h):
    return {s["skill"]: s for s in client.get(f"/api/analytics/skills/{code}", headers=h).get_json()["skills"]}


def test_pipeline_produces_skills_and_explained_careers(client, world):
    setup_data()
    code, h = make_student(client, world)
    assert play(client, h, 6).status_code == 200
    sk = skills_of(client, code, h)
    assert len(sk) == 20
    assert sk["planning"]["score"] is not None and sk["problem_solving"]["score"] is not None
    assert sk["memory"]["score"] is not None                      # 3 correct probes
    assert sk["mathematical_reasoning"]["score"] is None          # this student has not played the game that measures it
    assert sk["mathematical_reasoning"]["label"] == "Not enough data"
    assert sk["communication"]["measurable_yet"] is True and sk["communication"]["score"] is None   # Arts game not played

    c = client.get(f"/api/analytics/careers/{code}", headers=h).get_json()
    assert 3 <= len(c["careers"]) <= 5
    top = c["careers"][0]
    assert top["contributing_skills"] and top["evidence_coverage"] >= 50 and "disclaimer" in c
    assert all(x["evidence_coverage"] >= 50 for x in c["careers"])
    assert c["stated_interests"] == ["Science games explored"]
    # only professions whose profile is mostly measurable appear: no Arts/Commerce career yet
    assert not {"Journalist", "Chartered Accountant"} & {x["profession"] for x in c["careers"]}
    assert CareerRecommendation.query.count() == len(c["careers"])


def test_one_easy_level_is_capped_and_thin_evidence_is_not_scored_high(client, world):
    setup_data()
    code, h = make_student(client, world)
    play(client, h, 1, probes=0)
    for s in skills_of(client, code, h).values():
        assert s["score"] is None or s["score"] <= 70            # easy cap
    assert skills_of(client, code, h)["memory"]["score"] is None   # no memory evidence


def test_hints_lower_reasoning_skills_but_not_memory(client, world):
    setup_data()
    c1, h1 = make_student(client, world, roll=1, name="Clean")
    c2, h2 = make_student(client, world, roll=2, name="Hinty")
    play(client, h1, 4)
    play(client, h2, 4, hints=3)
    a, b = skills_of(client, c1, h1), skills_of(client, c2, h2)
    assert b["problem_solving"]["score"] < a["problem_solving"]["score"]
    assert b["planning"]["score"] < a["planning"]["score"]
    assert b["memory"]["score"] == a["memory"]["score"]


def test_normalised_rows_saved_and_raw_rows_untouched(client, world):
    setup_data()
    code, h = make_student(client, world)
    play(client, h, 4)
    raw = GameParameterResult.query.filter_by(scoring_version="raw-v1").all()
    scored = GameParameterResult.query.filter_by(scoring_version="v1").all()
    assert len(raw) == len(scored) == 20
    assert all(r.normalized_score is None for r in raw)
    assert any(r.normalized_score is not None for r in scored)
    assert SkillScore.query.filter_by(scoring_version="v1").count() == 20


def test_student_summary_only_lists_played_games(client, world):
    setup_data()
    code, h = make_student(client, world)
    assert client.get(f"/api/analytics/student/{code}", headers=h).get_json()["games"] == []
    play(client, h, 3)
    r = client.get(f"/api/analytics/student/{code}", headers=h).get_json()
    assert [g["game_id"] for g in r["games"]] == [KEY]
    assert len(r["games"][0]["parameters"]) == 20


def test_access_control(client, world):
    setup_data()
    code1, h1 = make_student(client, world, roll=1)
    code2, h2 = make_student(client, world, roll=2, name="Other")
    play(client, h1, 3)
    # another student: not found (cannot even probe which IDs exist)
    assert client.get(f"/api/analytics/skills/{code1}", headers=h2).status_code == 404
    assert client.get(f"/api/analytics/careers/{code1}", headers=h2).status_code == 404
    assert client.get(f"/api/analytics/student/{code1}", headers=h2).status_code == 404
    assert client.get("/api/analytics/skills/DYP-STU-9999", headers=h1).status_code == 404
    assert client.get(f"/api/analytics/skills/{code1}").status_code == 401
    # assigned teacher and admin: allowed
    th = auth(client, "teacher", world["teacher_id"], "Teach1234")
    assert client.get(f"/api/analytics/skills/{code1}", headers=th).status_code == 200
    assert client.get(f"/api/analytics/skills/{code1}", headers=world["admin"]).status_code == 200
    # a teacher of the same school with NO class assignment cannot see the student
    client.post("/api/admin/teachers", json={"school_code": "DYP", "name": "T Two", "email": "t2@x.com",
                                             "password": "Teach1234"}, headers=world["admin"])
    th2 = auth(client, "teacher", "DYP-TEA-002", "Teach1234")
    assert client.get(f"/api/analytics/skills/{code1}", headers=th2).status_code == 404
    assert client.get(f"/api/analytics/careers/{code1}", headers=th2).status_code == 404


def test_game_summary_scoped_to_teacher_students(client, world):
    setup_data()
    code, h = make_student(client, world)
    play(client, h, 3)
    th = auth(client, "teacher", world["teacher_id"], "Teach1234")
    r = client.get(f"/api/analytics/game/{KEY}", headers=th).get_json()
    assert r["students_in_scope"] == 1 and r["students_played"] == 1 and "step_efficiency" in r["parameters"]
    client.post("/api/admin/teachers", json={"school_code": "DYP", "name": "T Two", "email": "t2@x.com",
                                             "password": "Teach1234"}, headers=world["admin"])
    th2 = auth(client, "teacher", "DYP-TEA-002", "Teach1234")
    assert client.get(f"/api/analytics/game/{KEY}", headers=th2).get_json()["students_in_scope"] == 0
    assert client.get(f"/api/analytics/game/{KEY}", headers=h).status_code == 403   # students: no


def test_admin_can_change_weights_without_code_and_rescore(client, world):
    setup_data()
    code, h = make_student(client, world)
    play(client, h, 4, rt=1.0)   # fast pace: timing parameters score below the cap, so weights matter
    before = skills_of(client, code, h)["planning"]["score"]
    cfg = client.get("/api/admin/scoring-config", headers=world["admin"]).get_json()
    assert f"{KEY}.planning_horizon" in cfg["skills"]["planning"] and "Software Engineer" in cfg["professions"]

    r = client.put("/api/admin/scoring-config", headers=world["admin"], json={
        "skills": {"planning": {f"{KEY}.step_efficiency": 5}}, "rescore": True})
    assert r.status_code == 200
    after = skills_of(client, code, h)["planning"]["score"]
    assert after != before                                       # weights changed -> result changed
    assert client.get("/api/admin/scoring-config", headers=world["admin"]).get_json()["skills"]["planning"] == {f"{KEY}.step_efficiency": 5}

    r = client.put("/api/admin/scoring-config", headers=world["admin"], json={
        "professions": {"Software Engineer": {"planning": 4, "problem_solving": 1}}})
    assert r.status_code == 200
    from app.models import AuditLog
    assert AuditLog.query.filter_by(action="SCORING_CONFIG_UPDATED").count() == 2


def test_scoring_config_validation_and_authorisation(client, world):
    setup_data()
    code, h = make_student(client, world)
    th = auth(client, "teacher", world["teacher_id"], "Teach1234")
    put = lambda body, hh=world["admin"]: client.put("/api/admin/scoring-config", json=body, headers=hh)
    assert put({"skills": {"planning": {"x": 1}}}, h).status_code == 403
    assert put({"skills": {"planning": {"x": 1}}}, th).status_code == 403
    assert put({}).status_code == 400
    assert put({"skills": {"nope": {f"{KEY}.step_efficiency": 1}}}).status_code == 400
    assert put({"skills": {"planning": {"BAD.param": 1}}}).status_code == 400
    assert put({"skills": {"planning": {f"{KEY}.total_moves": 1}}}).status_code == 400      # informational: not scoreable
    assert put({"skills": {"planning": {f"{KEY}.step_efficiency": -2}}}).status_code == 400
    assert put({"skills": {"planning": {f"{KEY}.step_efficiency": "x"}}}).status_code == 400
    assert put({"professions": {"Nobody": {"planning": 1}}}).status_code == 400
    assert put({"professions": {"Software Engineer": {"nope": 1}}}).status_code == 400
    # nothing was changed by the rejected requests
    cfg = client.get("/api/admin/scoring-config", headers=world["admin"]).get_json()
    assert f"{KEY}.planning_horizon" in cfg["skills"]["planning"]
