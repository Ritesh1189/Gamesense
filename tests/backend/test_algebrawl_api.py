import uuid
from datetime import datetime, timedelta, timezone

from app.game_engine.algebrawl import solve_all
from app.game_engine.tube_sorter import solve as solve_tubes
from app.models import GameParameterResult, SkillCategory
from app.services.seed_games import seed_games
from app.services.seed_scoring import seed_scoring

from conftest import auth, student_payload

ALG = "SUPER_ALGEBRAWL"
TTCS = "TEST_TUBE_COLOR_SORTER"


def setup_data():
    seed_games()
    seed_scoring()


def make_student(client, world, roll=1, name="Ritesh Ture"):
    sid = client.post("/api/students/register", json=student_payload(world, roll_number=roll, name=name)).get_json()["student_id"]
    return sid, auth(client, "student", sid, "Student123")


class Clock:
    def __init__(self):
        self.t, self.events = datetime.now(timezone.utc), []

    def ev(self, etype, act=None, gap=2.0, **kw):
        self.t += timedelta(seconds=gap)
        md = kw.pop("md", {})
        self.events.append({"event_uid": uuid.uuid4().hex, "event_type": etype, "activity_id": act,
                            "timestamp": self.t.isoformat(), "metadata": md, **kw})


def solve_phase(ph, ops):
    values = [u["value"] for u in ph["squad"]]
    r = solve_all(values, ops)[ph["target"]]
    return r["start"], r["chain"]


def play_alg(client, h, n_levels, probes=3, rt=3.0):
    """Play the first n Algebrawl levels optimally through the public API, then complete the session."""
    sid = client.post(f"/api/games/{ALG}/start", headers=h).get_json()["session_id"]
    levels = client.get(f"/api/games/{ALG}", headers=h).get_json()["levels"][:n_levels]
    c = Clock()
    for lvl in levels:
        act = lvl["level_key"]
        c.ev("LEVEL_START", act)
        for w, wave in enumerate(lvl["waves"]):
            for p, ph in enumerate(wave["phases"]):
                start, chain = solve_phase(ph, lvl["allowed_ops"])
                c.ev("BATTLE_START", act, md={"wave": w, "phase": p})
                c.ev("START_UNIT", act, md={"unit": start})
                for s in chain:
                    c.ev("EQUATION_STEP", act, response_time=rt, md={"op": s["op"], "unit": s["unit"]})
                c.ev("ATTACK", act, response_time=1.0, md={"wave": w, "phase": p, "start": start,
                                                           "steps": chain, "calc_time_s": 6.0})
        c.ev("LEVEL_COMPLETE", act, md={"duration_s": 60})
    first = levels[0]["waves"][0]["phases"][0]
    for _ in range(probes):
        c.ev("MEMORY_PROBE", levels[0]["level_key"], md={"kind": "target", "wave": 0, "phase": 0, "chosen": first["target"]})
    assert client.post(f"/api/games/{ALG}/events", json={"session_id": sid, "events": c.events}, headers=h).status_code == 201
    return client.post(f"/api/games/{ALG}/complete", json={"session_id": sid}, headers=h)


def play_tubes(client, h, n_levels):
    sid = client.post(f"/api/games/{TTCS}/start", headers=h).get_json()["session_id"]
    levels = client.get(f"/api/games/{TTCS}", headers=h).get_json()["levels"][:n_levels]
    c = Clock()
    for lvl in levels:
        c.ev("LEVEL_START", lvl["level_key"])
        for s, d in solve_tubes(lvl["tubes"])["moves"]:
            c.ev("POUR", lvl["level_key"], response_time=3.0, md={"source": s, "destination": d})
        c.ev("LEVEL_COMPLETE", lvl["level_key"], md={"duration_s": 40})
    for _ in range(3):
        c.ev("MEMORY_PROBE", levels[0]["level_key"], md={"tube": 0, "chosen_colour": levels[0]["tubes"][0][0]})
    client.post(f"/api/games/{TTCS}/events", json={"session_id": sid, "events": c.events}, headers=h)
    return client.post(f"/api/games/{TTCS}/complete", json={"session_id": sid}, headers=h)


def skills(client, code, h):
    return {s["skill"]: s for s in client.get(f"/api/analytics/skills/{code}", headers=h).get_json()["skills"]}


def test_algebrawl_detail_shows_battle_but_not_the_solution(client, world):
    setup_data()
    code, h = make_student(client, world)
    d = client.get(f"/api/games/{ALG}", headers=h).get_json()
    assert d["playable"] and len(d["levels"]) == 9
    lvl = d["levels"][0]
    assert set(lvl) >= {"allowed_ops", "king_hp", "waves", "difficulty"}
    ph = lvl["waves"][0]["phases"][0]
    assert set(ph) == {"squad", "target"} and ph["squad"][0]["kind"] == "KING"
    assert "optimal" not in str(d) and "chain" not in str(d)
    assert d["levels"][2]["waves"][1]["boss"] is True and len(d["levels"][2]["waves"][1]["phases"]) == 2


def test_each_game_only_accepts_its_own_event_types(client, world):
    setup_data()
    code, h = make_student(client, world)
    a = client.post(f"/api/games/{ALG}/start", headers=h).get_json()["session_id"]
    t = client.post(f"/api/games/{TTCS}/start", headers=h).get_json()["session_id"]

    def post(game, sid, etype):
        ev = {"event_uid": uuid.uuid4().hex, "event_type": etype, "activity_id": "LEVEL-01",
              "timestamp": datetime.now(timezone.utc).isoformat()}
        return client.post(f"/api/games/{game}/events", json={"session_id": sid, "events": [ev]}, headers=h).status_code

    assert post(ALG, a, "ATTACK") == 201 and post(ALG, a, "POUR") == 400
    assert post(TTCS, t, "POUR") == 201 and post(TTCS, t, "ATTACK") == 400
    # a session belongs to one game
    assert post(TTCS, a, "POUR") == 400


def test_full_algebrawl_play_stores_20_parameters_and_scores_maths(client, world):
    setup_data()
    code, h = make_student(client, world)
    r = play_alg(client, h, 6).get_json()
    assert r["integrity"]["tamper_events"] == 0 and r["levels_completed"] == 6
    assert len(r["parameters"]) == 20
    p = r["parameters"]
    assert p["operation_efficiency"]["raw"] == 100 and p["unit_resource_management"]["raw"] == 100
    assert p["numerical_working_memory"]["raw"] == 100 and p["target_mismatch_rate"]["raw"] == 0
    assert p["adaptive_strategy"] == {"raw": None, "sufficient_data": False}        # never failed an attack
    assert GameParameterResult.query.filter_by(scoring_version="raw-v1").count() == 20
    assert GameParameterResult.query.filter_by(scoring_version="v1").count() == 20

    sk = skills(client, code, h)
    assert sk["mathematical_reasoning"]["score"] is not None          # new in this game
    assert sk["numerical_accuracy"]["score"] is not None              # a Commerce skill, evidenced by maths play
    assert sk["memory"]["score"] is not None                          # only this game's weights count: 4/4
    assert sk["communication"]["score"] is None
    careers = client.get(f"/api/analytics/careers/{code}", headers=h).get_json()["careers"]
    names = {c["profession"] for c in careers}
    assert careers and names & {"Mathematician", "Data Scientist", "Statistician", "Physicist", "Computer Scientist"}


def test_forged_attacks_do_not_inflate_results(client, world):
    setup_data()
    code, h = make_student(client, world)
    sid = client.post(f"/api/games/{ALG}/start", headers=h).get_json()["session_id"]
    c = Clock()
    c.ev("LEVEL_START", "LEVEL-01")
    c.ev("BATTLE_START", "LEVEL-01", md={"wave": 0, "phase": 0})
    c.ev("ATTACK", "LEVEL-01", md={"wave": 0, "phase": 0, "start": 0, "steps": [{"op": "add", "unit": 0}], "calc_time_s": 1})
    c.ev("LEVEL_COMPLETE", "LEVEL-01", md={"duration_s": 1})                       # claims victory without winning
    client.post(f"/api/games/{ALG}/events", json={"session_id": sid, "events": c.events}, headers=h)
    r = client.post(f"/api/games/{ALG}/complete", json={"session_id": sid}, headers=h).get_json()
    assert r["levels_completed"] == 0 and r["integrity"]["tamper_events"] == 2
    assert skills(client, code, h)["mathematical_reasoning"]["score"] is None
    assert client.get(f"/api/games/{ALG}", headers=h).get_json()["completed_levels"] == ["LEVEL-01"]   # claim is stored raw...
    # ...but the analysed attempt is not completed, so it cannot feed any score
    from app.models import GameAttempt
    assert [a.completed for a in GameAttempt.query.all()] == [False]


def test_both_games_combine_into_one_cross_game_profile(client, world):
    setup_data()
    code, h = make_student(client, world)
    play_tubes(client, h, 4)
    only_tubes = skills(client, code, h)
    assert only_tubes["mathematical_reasoning"]["score"] is None
    play_alg(client, h, 6)
    both = skills(client, code, h)
    assert both["mathematical_reasoning"]["score"] is not None
    # shared skills now draw on both games' evidence
    assert both["planning"]["evidence_count"] > only_tubes["planning"]["evidence_count"]
    assert both["memory"]["evidence_count"] > only_tubes["memory"]["evidence_count"]
    summary = client.get(f"/api/analytics/student/{code}", headers=h).get_json()
    assert [g["game_id"] for g in summary["games"]] == [TTCS, ALG]
    # Mathematical-reasoning evidence also opens up more maths-heavy professions than tubes alone
    c = client.get(f"/api/analytics/careers/{code}", headers=h).get_json()["careers"]
    assert any("mathematical_reasoning" in [s["skill"] for s in x["contributing_skills"]] for x in c)


def test_admin_weights_for_algebrawl_parameters_are_editable(client, world):
    setup_data()
    cfg = client.get("/api/admin/scoring-config", headers=world["admin"]).get_json()
    assert f"{ALG}.operation_efficiency" in cfg["skills"]["mathematical_reasoning"]
    assert f"{TTCS}.step_efficiency" in cfg["skills"]["problem_solving"]                 # earlier game kept
    r = client.put("/api/admin/scoring-config", headers=world["admin"], json={
        "skills": {"mathematical_reasoning": {f"{ALG}.operation_efficiency": 4, f"{ALG}.multi_step_depth": 1}}})
    assert r.status_code == 200
    bad = client.put("/api/admin/scoring-config", headers=world["admin"], json={
        "skills": {"mathematical_reasoning": {f"{ALG}.total_operations": 1}}})            # informational: rejected
    assert bad.status_code == 400


def test_reseeding_keeps_admin_edits_and_does_not_duplicate(client, world):
    setup_data()
    client.put("/api/admin/scoring-config", headers=world["admin"], json={
        "skills": {"planning": {f"{TTCS}.step_efficiency": 9}}})
    seed_scoring()
    seed_games()
    planning = SkillCategory.query.filter_by(skill_key="planning").one().parameter_weights
    assert planning[f"{TTCS}.step_efficiency"] == 9 and f"{TTCS}.planning_horizon" not in planning
    assert f"{ALG}.strategic_planning_horizon" in planning


# ---------------------------------------------------------------- hints
def test_hints_always_lead_to_the_target_in_the_optimal_number_of_steps():
    from app.game_engine.algebrawl import evaluate, generate_level, next_hint
    for lv in range(1, 10):
        cfg = generate_level(lv)
        for w in cfg["waves"]:
            for ph in w["phases"]:
                vals, ops, tgt = [u["value"] for u in ph["squad"]], cfg["allowed_ops"], ph["target"]
                h = next_hint(vals, ops, tgt)
                assert h["kind"] == "start"
                start, steps = h["start"], []
                while (h := next_hint(vals, ops, tgt, start, steps))["kind"] == "step":
                    steps.append(h["step"])
                assert h["kind"] == "attack" and len(steps) == ph["optimal_steps"]
                assert evaluate(vals, start, steps, ops) == (tgt, None)


def test_hint_recovers_from_a_dead_end_and_rejects_bad_chains():
    import pytest
    from app.game_engine.algebrawl import next_hint
    vals, ops = [2, 3, 5], ["add", "mul"]
    # 2 x 3 x 5 = 30 is the only way to 30; starting from 5 + 3 = 8 is a dead end for 30
    h = next_hint(vals, ops, 30, 2, [{"op": "add", "unit": 1}])
    assert h["kind"] == "restart" and h["remaining"] == 2
    with pytest.raises(ValueError):
        next_hint(vals, ops, 30, 0, [{"op": "mul", "unit": 0}])      # unit reused
    with pytest.raises(ValueError):
        next_hint(vals, ops, 30, 9, [])                              # unknown unit


def test_algebrawl_hint_endpoint_gives_one_step_and_is_logged_as_a_hint(client, world):
    setup_data()
    code, h = make_student(client, world)
    d = client.get(f"/api/games/{ALG}", headers=h).get_json()
    lvl = d["levels"][0]
    body = {"level": "LEVEL-01", "wave": 0, "phase": 0, "start": None, "steps": []}
    r = client.post(f"/api/games/{ALG}/hint", json=body, headers=h)
    assert r.status_code == 200 and r.get_json()["hint"]["kind"] == "start"
    assert "optimal" not in r.get_data(as_text=True)
    for bad in ({**body, "level": "NOPE"}, {**body, "wave": 99}, {**body, "wave": True}, {**body, "start": 0, "steps": [{"op": "div", "unit": 1}]}):
        assert client.post(f"/api/games/{ALG}/hint", json=bad, headers=h).status_code == 400
    # the client may log the hint, and it is a recognised event type for this game
    sid = client.post(f"/api/games/{ALG}/start", headers=h).get_json()["session_id"]
    ev = {"event_uid": uuid.uuid4().hex, "event_type": "HINT_USED", "activity_id": "LEVEL-01",
          "timestamp": datetime.now(timezone.utc).isoformat(), "metadata": {"wave": 0, "phase": 0}}
    assert client.post(f"/api/games/{ALG}/events", json={"session_id": sid, "events": [ev]}, headers=h).status_code == 201
    assert client.post(f"/api/games/{ALG}/complete", json={"session_id": sid}, headers=h).status_code in (200, 201)
