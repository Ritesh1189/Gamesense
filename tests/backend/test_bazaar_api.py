import uuid
from datetime import datetime, timedelta, timezone

from app.game_engine import bazaar as B
from app.models import GameAttempt, GameParameterResult
from app.services.seed_games import seed_games
from app.services.seed_scoring import seed_scoring

from conftest import auth, student_payload
from test_algebrawl_api import play_alg

KEY = "BAZAAR_BOSS"


def setup_data():
    seed_games()
    seed_scoring()


def make_student(client, world, roll=1, name="Ritesh Ture"):
    sid = client.post("/api/students/register", json=student_payload(world, roll_number=roll, name=name)).get_json()["student_id"]
    return sid, auth(client, "student", sid, "Student123")


class Log:
    def __init__(self, act):
        self.t, self.events, self.act = datetime.now(timezone.utc), [], act

    def ev(self, etype, rt=None, **md):
        self.t += timedelta(seconds=2)
        self.events.append({"event_uid": uuid.uuid4().hex, "event_type": etype, "activity_id": self.act,
                            "response_time": rt, "timestamp": self.t.isoformat(), "metadata": md})


def play_bazaar(client, h, level_no=1, days=10, finish=True):
    """Run a sensible shop through the public API and (optionally) complete the session."""
    sid = client.post(f"/api/games/{KEY}/start", headers=h).get_json()["session_id"]
    level = client.get(f"/api/games/{KEY}", headers=h).get_json()["levels"][level_no - 1]
    cfg, log = level, Log(level["level_key"])
    state = B.new_state(cfg)
    log.ev("LEVEL_START")
    for day in range(1, days + 1):
        d = cfg["daily"][day - 1]
        log.ev("DAY_START", day=day)
        log.ev("MARKET_VIEW", day=day)
        for p in cfg["products"]:
            need = p["base_demand"] - B.stock_units(state, p["id"])
            if need > 0:
                state, _, err = B.buy(state, cfg, d, p["id"], "local", need)
                assert err is None
                log.ev("BUY", rt=2.0, product=p["id"], supplier="local", qty=need)
        for p in cfg["products"]:
            state, _ = B.set_price(state, d, p["id"], d["ref"][p["id"]], 0)
            log.ev("SET_PRICE", rt=2.0, product=p["id"], price=d["ref"][p["id"]], discount=0)
        if day in cfg["calc_check_days"]:
            log.ev("CALC_CHECK", answer=B.forecast_profit_paise(state) / 100)
        log.ev("END_DAY", day=day)
        state, rep = B.sim_day(state, cfg, d)
    if finish:
        log.ev("LEVEL_COMPLETE")
    for i in range(0, len(log.events), 200):
        r = client.post(f"/api/games/{KEY}/events", json={"session_id": sid, "events": log.events[i:i + 200]}, headers=h)
        assert r.status_code == 201, r.get_json()
    return client.post(f"/api/games/{KEY}/complete", json={"session_id": sid}, headers=h)


def skills(client, code, h):
    return {s["skill"]: s for s in client.get(f"/api/analytics/skills/{code}", headers=h).get_json()["skills"]}


def test_bazaar_boss_is_playable_with_three_scenarios(client, world):
    setup_data()
    code, h = make_student(client, world)
    games = client.get("/api/games", headers=h).get_json()
    assert [g["playable"] for g in games] == [True, True, True, True]
    d = client.get(f"/api/games/{KEY}", headers=h).get_json()
    assert [l["difficulty"] for l in d["levels"]] == ["EASY", "MEDIUM", "HARD"]
    lvl = d["levels"][0]
    assert lvl["start_cash"] == 1_000_000 and len(lvl["daily"]) == 10 and len(lvl["suppliers"]) == 3
    assert {p["id"] for p in lvl["products"]} == {"milk", "biscuits", "soap", "notebook"}
    assert d["completed_levels"] == []


def test_each_game_only_accepts_its_own_events(client, world):
    setup_data()
    code, h = make_student(client, world)
    sid = client.post(f"/api/games/{KEY}/start", headers=h).get_json()["session_id"]

    def post(etype):
        ev = {"event_uid": uuid.uuid4().hex, "event_type": etype, "activity_id": "LEVEL-01",
              "timestamp": datetime.now(timezone.utc).isoformat()}
        return client.post(f"/api/games/{KEY}/events", json={"session_id": sid, "events": [ev]}, headers=h).status_code

    assert post("BUY") == 201 and post("END_DAY") == 201
    assert post("POUR") == 400 and post("ATTACK") == 400 and post("HACK") == 400


def test_full_ten_day_run_stores_20_parameters_and_scores_commerce_skills(client, world):
    setup_data()
    code, h = make_student(client, world)
    r = play_bazaar(client, h).get_json()
    assert r["integrity"]["tamper_events"] == 0 and r["levels_completed"] == 1
    p = r["parameters"]
    assert len(p) == 20
    assert p["profit_margin"]["raw"] > 0 and p["budget_adherence"]["raw"] == 100
    assert p["calculation_accuracy"]["raw"] == 100                   # five checks, all correct
    assert p["information_use"]["raw"] == 100
    assert p["loss_recovery"] == {"raw": None, "sufficient_data": False}   # no loss day, so nothing to measure
    assert GameParameterResult.query.filter_by(scoring_version="raw-v1").count() == 20
    assert [a.completed for a in GameAttempt.query.all()] == [True]

    sk = skills(client, code, h)
    for name in ("financial_planning", "budget_management", "decision_making", "business_strategy",
                 "risk_management", "numerical_accuracy"):
        assert sk[name]["score"] is not None, name                  # Commerce skills measured for the first time
    assert sk["communication"]["score"] is None                     # no Arts game yet
    assert max(s["score"] for s in sk.values() if s["score"] is not None) <= 70   # easy scenario: capped
    careers = client.get(f"/api/analytics/careers/{code}", headers=h).get_json()["careers"]
    names = {c["profession"] for c in careers}
    assert names & {"Chartered Accountant", "Financial Analyst", "Business Manager", "Entrepreneur", "Banker",
                    "Investment Analyst", "Auditor", "Supply Chain Manager", "Marketing Manager", "Economist"}


def test_incomplete_run_is_not_scored_as_a_win(client, world):
    setup_data()
    code, h = make_student(client, world)
    r = play_bazaar(client, h, days=5, finish=False).get_json()
    assert r["levels_completed"] == 0
    assert skills(client, code, h)["financial_planning"]["score"] is None      # a half-played shop gives no score


def test_forged_completion_is_rejected(client, world):
    setup_data()
    code, h = make_student(client, world)
    sid = client.post(f"/api/games/{KEY}/start", headers=h).get_json()["session_id"]
    log = Log("LEVEL-01")
    log.ev("LEVEL_START")
    log.ev("LEVEL_COMPLETE")                                         # claims victory with no play at all
    log.ev("DAY_START", day=1)
    log.ev("BUY", product="soap", supplier="local", qty=10_000)      # more than the cash allows
    client.post(f"/api/games/{KEY}/events", json={"session_id": sid, "events": log.events}, headers=h)
    r = client.post(f"/api/games/{KEY}/complete", json={"session_id": sid}, headers=h).get_json()
    assert r["levels_completed"] == 0 and r["integrity"]["tamper_events"] >= 1
    assert all(not a.completed for a in GameAttempt.query.all())


def test_three_games_combine_into_one_profile(client, world):
    setup_data()
    code, h = make_student(client, world)
    play_alg(client, h, 4)
    only_alg = skills(client, code, h)
    assert only_alg["financial_planning"]["score"] is None
    play_bazaar(client, h)
    both = skills(client, code, h)
    assert both["financial_planning"]["score"] is not None
    # numerical accuracy now draws on maths (Science) AND shop calculations (Commerce)
    assert both["numerical_accuracy"]["evidence_count"] > only_alg["numerical_accuracy"]["evidence_count"]
    assert both["analytical_thinking"]["evidence_count"] > only_alg["analytical_thinking"]["evidence_count"]
    summary = client.get(f"/api/analytics/student/{code}", headers=h).get_json()
    assert [g["game_id"] for g in summary["games"]] == ["SUPER_ALGEBRAWL", KEY]
    assert {g["stream"] for g in summary["games"]} == {"SCIENCE", "COMMERCE"}
    careers = client.get(f"/api/analytics/careers/{code}", headers=h).get_json()["careers"]
    assert careers and all(c["evidence_coverage"] >= 50 for c in careers)


def test_bazaar_weights_are_admin_editable_and_validated(client, world):
    setup_data()
    cfg = client.get("/api/admin/scoring-config", headers=world["admin"]).get_json()
    assert f"{KEY}.profit_margin" in cfg["skills"]["financial_planning"]
    ok = client.put("/api/admin/scoring-config", headers=world["admin"], json={
        "skills": {"financial_planning": {f"{KEY}.profit_margin": 5, f"{KEY}.stock_accuracy": 1}}})
    assert ok.status_code == 200
    bad = client.put("/api/admin/scoring-config", headers=world["admin"], json={
        "skills": {"financial_planning": {f"{KEY}.loan_usage": 1}}})                       # informational: rejected
    assert bad.status_code == 400


def test_scenario_is_identical_for_every_student(client, world):
    setup_data()
    c1, h1 = make_student(client, world, roll=1)
    c2, h2 = make_student(client, world, roll=2, name="Other")
    a = client.get(f"/api/games/{KEY}", headers=h1).get_json()["levels"]
    b = client.get(f"/api/games/{KEY}", headers=h2).get_json()["levels"]
    assert a == b
