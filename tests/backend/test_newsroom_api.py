import uuid
from datetime import datetime, timedelta, timezone

from app.extensions import db
from app.game_engine import newsroom as N
from app.models import GameAttempt, GameParameterResult, GameplayEvent
from app.services.seed_games import seed_games
from app.services.seed_scoring import seed_scoring

from conftest import auth, student_payload
from test_algebrawl_api import play_alg
from test_bazaar_api import play_bazaar
from test_algebrawl_api import play_tubes

KEY = "NEWSROOM_RUSH"
URL = f"/api/games/{KEY}"
IDEAL = {"selected": ["c1", "c2", "c5", "c3", "c4"], "rejected": ["c6", "c7", "c8"], "headline": "h1", "lead": "l1", "ethics": "e2"}


def setup_data():
    seed_games()
    seed_scoring()


def make_student(client, world, roll=1, name="Ritesh Ture"):
    sid = client.post("/api/students/register", json=student_payload(world, roll_number=roll, name=name)).get_json()["student_id"]
    return sid, auth(client, "student", sid, "Student123")


class Desk:
    """Drives the real endpoints the way the browser does, with a steady client clock."""

    def __init__(self, client, h):
        self.client, self.h, self.t = client, h, datetime.now(timezone.utc)
        self.sid = client.post(f"/api/games/{KEY}/start", headers=h).get_json()["session_id"]

    def ts(self):
        self.t += timedelta(seconds=1)
        return self.t.isoformat()

    def post(self, path, **body):
        return self.client.post(f"{URL}/{path}", json={"session_id": self.sid, "timestamp": self.ts(), **body}, headers=self.h)

    def ingest(self, *events):
        evs = [{"event_uid": uuid.uuid4().hex, "event_type": t, "activity_id": "LEVEL-01", "timestamp": self.ts(),
                "response_time": rt, "metadata": md} for t, rt, md in events]
        return self.client.post(f"/api/games/{KEY}/events", json={"session_id": self.sid, "events": evs}, headers=self.h)

    def start_edition(self):
        assert self.ingest(("LEVEL_START", None, {})).status_code == 201

    def play_round(self, n, sub=None, late=False, investigate=None):
        sub = sub or IDEAL
        assert self.post("start-round", round=n).status_code == 200
        for c in (sub["selected"] if investigate is None else investigate):
            assert self.post("investigate", round=n, card=c, response_time=2.0).status_code == 200
        decisions = [("CARD_USE", 2.0, {"round": n, "card": c}) for c in sub["selected"]]
        decisions += [("CARD_REJECT", 2.0, {"round": n, "card": c}) for c in sub["rejected"]]
        decisions += [("HEADLINE_CHOOSE", 2.0, {"round": n, "option": sub["headline"]}),
                      ("LEAD_CHOOSE", 2.0, {"round": n, "option": sub["lead"]}),
                      ("ETHICS_CHOOSE", 2.0, {"round": n, "option": sub["ethics"]})]
        assert self.ingest(*decisions).status_code == 201
        if late:
            age_round(self.sid, n, 0.6 * N.ROUNDS[n - 1]["time_limit_s"])
            assert self.post("late", round=n).get_json()["late"] is not None
        r = self.post("review", round=n, submission=sub, final=True)
        assert r.status_code == 200, r.get_json()
        return r.get_json()

    def edition(self, subs=None, late=True, investigate=None):
        self.start_edition()
        for n in range(1, 6):
            self.play_round(n, (subs or {}).get(n), late=late and n > 1, investigate=investigate)
        assert self.ingest(("LEVEL_COMPLETE", None, {})).status_code == 201
        return self.client.post(f"{URL}/complete", json={"session_id": self.sid}, headers=self.h)


def age_round(session_code, n, seconds):
    """Pretend `seconds` of the round have passed (moves the server-side start back in time)."""
    from app.models import GameSession
    s = GameSession.query.filter_by(session_code=session_code).one()
    ev = [e for e in GameplayEvent.query.filter_by(session_id=s.id, event_type="ROUND_START").order_by(GameplayEvent.id)
          if e.event_metadata["round"] == n][-1]
    ev.server_timestamp = datetime.now(timezone.utc) - timedelta(seconds=seconds)
    db.session.commit()


def skills(client, code, h):
    return {s["skill"]: s for s in client.get(f"/api/analytics/skills/{code}", headers=h).get_json()["skills"]}


def test_newsroom_rush_is_playable_and_the_browser_gets_no_answers(client, world):
    setup_data()
    code, h = make_student(client, world)
    games = client.get("/api/games", headers=h).get_json()
    assert [g["playable"] for g in games] == [True, True, True, True]
    d = client.get(f"/api/games/{KEY}", headers=h).get_json()
    assert len(d["levels"]) == 1 and d["levels"][0]["difficulty"] == "HARD" and len(d["levels"][0]["rounds"]) == 5
    text = str(d)
    assert "verdict" not in text and "Verified" not in text and "'late'" not in text.replace("has_late_tip", "")
    assert set(d["levels"][0]["rounds"][0]["cards"][0]) == {"id", "kind", "text", "source"}


def test_an_inactive_game_cannot_be_started(client, world):
    from app.models import Game
    setup_data()
    code, h = make_student(client, world)
    Game.query.filter_by(game_key=KEY).one().is_active = False
    db.session.commit()
    assert client.post(f"/api/games/{KEY}/start", headers=h).status_code == 409


def test_start_round_is_idempotent_so_the_clock_cannot_be_reset(client, world):
    setup_data()
    code, h = make_student(client, world)
    d = Desk(client, h)
    first = d.post("start-round", round=1).get_json()
    age_round(d.sid, 1, 100)
    again = d.post("start-round", round=1).get_json()
    assert first["time_limit_s"] == 240 and first["elapsed_s"] == 0 and 99 <= again["elapsed_s"] <= 110
    assert GameplayEvent.query.filter_by(event_type="ROUND_START").count() == 1
    assert d.post("start-round", round=9).status_code == 400 and d.post("start-round", round=0).status_code == 400
    assert d.post("start-round", round="1").status_code == 400


def test_investigating_reveals_the_source_check_and_is_logged_by_the_server(client, world):
    setup_data()
    code, h = make_student(client, world)
    d = Desk(client, h)
    d.post("start-round", round=1)
    r = d.post("investigate", round=1, card="c8", response_time=3.5).get_json()
    assert r["card"] == "c8" and "false" in r["check"].lower()
    ev = GameplayEvent.query.filter_by(event_type="INVESTIGATE").one()
    assert ev.event_metadata == {"round": 1, "card": "c8"} and ev.response_time == 3.5
    assert d.post("investigate", round=1, card="zz").status_code == 400
    assert d.post("investigate", round=1, card="c9").status_code == 400            # round 1 has no late tip
    assert d.post("investigate", round=2, card="c9").status_code == 400            # tip not released (round not even started)


def test_late_tip_is_released_by_server_time_only(client, world):
    setup_data()
    code, h = make_student(client, world)
    d = Desk(client, h)
    d.post("start-round", round=2)
    early = d.post("late", round=2).get_json()
    assert early["late"] is None and early["ready_in_s"] > 100                       # 50% of 240s = 120s
    assert d.post("investigate", round=2, card="c9").status_code == 400
    age_round(d.sid, 2, 121)
    tip = d.post("late", round=2).get_json()["late"]
    assert tip["id"] == "c9" and set(tip) == {"id", "kind", "text", "source"}
    d.post("late", round=2)                                                          # asking again logs nothing new
    assert GameplayEvent.query.filter_by(event_type="LATE_CARD_SHOWN").count() == 1
    assert "unverified" in d.post("investigate", round=2, card="c9").get_json()["check"].lower()
    d.post("start-round", round=1)
    assert d.post("late", round=1).get_json() == {"late": None}                      # round 1 never has one


def test_draft_notes_do_not_publish_and_final_publish_gives_full_feedback(client, world):
    setup_data()
    code, h = make_student(client, world)
    d = Desk(client, h)
    d.post("start-round", round=1)
    bad = {"selected": ["c8"], "rejected": [], "headline": "h4", "lead": "l3", "ethics": "e1"}
    draft = d.post("review", round=1, submission=bad, final=False).get_json()
    assert draft["published"] is False and any("not safe to publish" in n for n in draft["notes"])
    assert "feedback" not in draft and not GameplayEvent.query.filter_by(event_type="PUBLISH").count()
    ready = d.post("review", round=1, submission=IDEAL, final=False).get_json()
    assert ready["notes"] == ["Your draft looks ready to publish."]
    pub = d.post("review", round=1, submission=IDEAL, final=True).get_json()
    assert pub["published"] and not pub["timed_out"] and pub["elapsed_s"] < 5
    by = {c["id"]: c for c in pub["feedback"]["cards"]}
    assert by["c8"]["verdict"] == "FAKE" and by["c8"]["rejected"] and by["c1"]["ok"]
    assert pub["feedback"]["scores"]["evidence_use"] == 100
    again = d.post("review", round=1, submission=IDEAL, final=True)
    assert again.status_code == 409                                                  # one publish per round attempt
    assert GameplayEvent.query.filter_by(event_type="PUBLISH").count() == 1
    assert GameplayEvent.query.filter_by(event_type="DRAFT_SUBMIT").count() == 2


def test_review_needs_a_started_round_and_a_valid_submission(client, world):
    setup_data()
    code, h = make_student(client, world)
    d = Desk(client, h)
    assert d.post("review", round=1, submission=IDEAL, final=True).status_code == 409
    d.post("start-round", round=1)
    for bad in (None, "x", {"selected": "c1"}, {"selected": [1]}, {"selected": ["c1"] * 13},
                {"selected": [], "headline": 5}, {"selected": ["waytoolongid"]}):
        assert d.post("review", round=1, submission=bad, final=True).status_code == 400, bad
    assert d.post("review", round=1, final=True).status_code == 400


def test_server_decides_when_a_round_ran_out_of_time(client, world):
    setup_data()
    code, h = make_student(client, world)
    d = Desk(client, h)
    d.post("start-round", round=1)
    age_round(d.sid, 1, 240 + N.TIMEOUT_GRACE_S + 20)
    r = d.post("review", round=1, submission=IDEAL, final=True).get_json()
    assert r["timed_out"] is True and r["elapsed_s"] > 240                            # still published, but marked late
    d.post("start-round", round=2)
    age_round(d.sid, 2, 240 - 2)                                                      # inside the limit
    assert d.post("review", round=2, submission=IDEAL, final=True).get_json()["timed_out"] is False


def test_a_new_round_attempt_can_start_only_after_publishing(client, world):
    setup_data()
    code, h = make_student(client, world)
    d = Desk(client, h)
    d.post("start-round", round=1)
    d.post("review", round=1, submission=IDEAL, final=True)
    assert d.post("start-round", round=1).status_code == 200
    assert GameplayEvent.query.filter_by(event_type="ROUND_START").count() == 2


def test_the_browser_cannot_send_server_only_events(client, world):
    setup_data()
    code, h = make_student(client, world)
    d = Desk(client, h)
    for etype in ("ROUND_START", "INVESTIGATE", "LATE_CARD_SHOWN", "DRAFT_SUBMIT", "PUBLISH"):
        assert d.ingest((etype, None, {"round": 1})).status_code == 400, etype
    assert d.ingest(("CARD_USE", 1.0, {"round": 1, "card": "c1"})).status_code == 201
    assert d.ingest(("POUR", None, {})).status_code == 400 and d.ingest(("ATTACK", None, {})).status_code == 400


def test_other_students_cannot_use_my_session(client, world):
    setup_data()
    a_code, a = make_student(client, world, roll=1)
    b_code, b = make_student(client, world, roll=2, name="Other")
    d = Desk(client, a)
    assert client.post(f"{URL}/start-round", json={"session_id": d.sid, "round": 1}, headers=b).status_code == 400
    assert client.post(f"{URL}/review", json={"session_id": d.sid, "round": 1, "submission": IDEAL, "final": True},
                       headers=b).status_code == 400
    th = auth(client, "teacher", world["teacher_id"], "Teach1234")
    assert client.post(f"{URL}/start-round", json={"session_id": d.sid, "round": 1}, headers=th).status_code == 403
    assert client.post(f"{URL}/start-round", json={"session_id": d.sid, "round": 1}).status_code == 401


def test_full_edition_stores_20_parameters_and_scores_arts_skills(client, world):
    setup_data()
    code, h = make_student(client, world)
    r = Desk(client, h).edition().get_json()
    assert r["integrity"]["tamper_events"] == 0 and r["levels_completed"] == 1 and len(r["parameters"]) == 20
    p = r["parameters"]
    for k in ("evidence_use", "perspective_balance", "fake_card_detection", "source_verification_rate",
              "ethical_choice_score", "responsibility_under_pressure"):
        assert p[k]["raw"] == 100, k
    assert GameParameterResult.query.filter_by(scoring_version="raw-v1").count() == 20
    assert [a.completed for a in GameAttempt.query.all()] == [True]
    sk = skills(client, code, h)
    for name in ("communication", "critical_thinking", "research", "creativity", "social_awareness",
                 "ethical_reasoning", "time_management"):
        assert sk[name]["score"] is not None, name
    assert sk["critical_thinking"]["score"] > 80 and sk["ethical_reasoning"]["score"] > 80
    careers = client.get(f"/api/analytics/careers/{code}", headers=h).get_json()["careers"]
    assert {c["profession"] for c in careers} & {"Journalist", "Lawyer", "Psychologist", "Teacher / Educator",
                                                  "Content Writer", "Historian", "Sociologist", "Public Policy Analyst",
                                                  "Civil Services Officer", "Translator / Editor"}


def test_careless_reporting_scores_low(client, world):
    setup_data()
    code, h = make_student(client, world)
    worst = {"selected": ["c8", "c7", "c6"], "rejected": [], "headline": "h4", "lead": "l3", "ethics": "e1"}
    Desk(client, h).edition(subs={n: worst for n in range(1, 6)}, investigate=[], late=False)
    sk = skills(client, code, h)
    assert sk["critical_thinking"]["score"] < 30 and sk["ethical_reasoning"]["score"] < 60
    assert sk["communication"]["score"] < 30 and sk["social_awareness"]["score"] < 30


def test_forged_completion_without_publishing_is_rejected(client, world):
    setup_data()
    code, h = make_student(client, world)
    d = Desk(client, h)
    d.start_edition()
    d.play_round(1)
    assert d.ingest(("LEVEL_COMPLETE", None, {})).status_code == 201                 # claims all five rounds
    r = client.post(f"{URL}/complete", json={"session_id": d.sid}, headers=h).get_json()
    assert r["levels_completed"] == 0 and r["integrity"]["tamper_events"] >= 1
    assert all(not a.completed for a in GameAttempt.query.all())
    assert skills(client, code, h)["critical_thinking"]["score"] is None


def test_all_four_games_combine_into_one_profile_across_all_three_streams(client, world):
    setup_data()
    code, h = make_student(client, world)
    play_tubes(client, h, 4)
    play_alg(client, h, 4)
    play_bazaar(client, h)
    Desk(client, h).edition()
    summary = client.get(f"/api/analytics/student/{code}", headers=h).get_json()
    assert [g["game_id"] for g in summary["games"]] == ["TEST_TUBE_COLOR_SORTER", "SUPER_ALGEBRAWL", "BAZAAR_BOSS", KEY]
    assert {g["stream"] for g in summary["games"]} == {"SCIENCE", "COMMERCE", "ARTS"}
    measured = [s for s in summary["skills"] if s["score"] is not None]
    assert {s["stream"] for s in measured} == {"SCIENCE", "COMMERCE", "ARTS"}
    assert len(measured) >= 18                                                       # nearly every skill now has evidence
    assert len(summary["careers"]) == 5 and all(c["evidence_coverage"] >= 50 for c in summary["careers"])


def test_newsroom_weights_are_admin_editable_and_validated(client, world):
    setup_data()
    cfg = client.get("/api/admin/scoring-config", headers=world["admin"]).get_json()
    assert f"{KEY}.fake_card_detection" in cfg["skills"]["critical_thinking"]
    ok = client.put("/api/admin/scoring-config", headers=world["admin"], json={
        "skills": {"critical_thinking": {f"{KEY}.fake_card_detection": 4, f"{KEY}.evidence_use": 1}}})
    assert ok.status_code == 200
    bad = client.put("/api/admin/scoring-config", headers=world["admin"], json={
        "skills": {"critical_thinking": {f"{KEY}.revision_count": 1}}})              # informational: rejected
    assert bad.status_code == 400
