import io
import json
import os

from pypdf import PdfReader

from app.extensions import db
from app.models import (CareerRecommendation, Notification, ReportHistory, SkillCategory, SkillScore, StudentReport)
from app.reports import fonts
from app.reports.data import integrity_hash
from app.services.seed_games import seed_games
from app.services.seed_scoring import seed_scoring

from conftest import auth, student_payload
from test_algebrawl_api import play_alg, play_tubes
from test_bazaar_api import play_bazaar
from test_newsroom_api import Desk


def setup_data():
    seed_games()
    seed_scoring()


def make_student(client, world, roll=1, name="Ritesh Ture"):
    code = client.post("/api/students/register", json=student_payload(world, roll_number=roll, name=name)).get_json()["student_id"]
    return code, auth(client, "student", code, "Student123")


def second_teacher(client, world):
    client.post("/api/admin/teachers", json={"school_code": "DYP", "name": "T Two", "email": "t2@x.com", "password": "Teach1234"},
                headers=world["admin"])
    return auth(client, "teacher", "DYP-TEA-002", "Teach1234")


def pages(data):
    return [p.extract_text() for p in PdfReader(io.BytesIO(data)).pages]


def generate(client, code, h, **body):
    return client.post(f"/api/reports/generate/{code}", json=body, headers=h)


def download(client, rid, h):
    return client.get(f"/api/reports/{rid}/download", headers=h)


def tubes_student(client, world, roll=1, name="Ritesh Ture", levels=3):
    code, h = make_student(client, world, roll, name)
    play_tubes(client, h, levels)
    return code, h


def all_four(client, world):
    code, h = make_student(client, world)
    play_tubes(client, h, 4)
    play_alg(client, h, 4)
    play_bazaar(client, h)
    Desk(client, h).edition()
    return code, h


# ---------------------------------------------------------------- what the report may be made from
def test_report_needs_at_least_one_finished_game(client, world, tmp_path):
    setup_data()
    code, h = make_student(client, world)
    r = generate(client, code, h)
    assert r.status_code == 409 and "Finish at least one game" in r.get_json()["error"]
    client.post("/api/games/BAZAAR_BOSS/start", headers=h)                      # started, never finished
    assert generate(client, code, h).status_code == 409
    assert StudentReport.query.count() == 0 and not (tmp_path / "reports").exists()


def test_generated_pdf_is_six_pages_with_the_students_own_details(client, world):
    setup_data()
    code, h = tubes_student(client, world)
    meta = generate(client, code, h).get_json()
    assert meta["report_id"] == f"RPT-{code}-001" and meta["games"] == ["Test Tube Color Sorter"]
    pdf = download(client, meta["report_id"], h)
    assert pdf.status_code == 200 and pdf.mimetype == "application/pdf" and pdf.data.startswith(b"%PDF")
    assert pdf.headers["Cache-Control"] == "no-store" and "attachment" in pdf.headers["Content-Disposition"]
    txt = pages(pdf.data)
    assert len(txt) == 6
    cover = txt[0]
    for needed in ("STUDENT SKILL &", "CAREER EXPLORATION", "REPORT", "Ritesh Ture", code, "DYP International",
                   "Class 10 / Division A", "Roll number", "CBSE", "Assessment date", meta["report_id"], "Test Tube Color Sorter"):
        assert needed in cover, needed
    for i, t in enumerate(txt[1:], start=2):
        assert f"Page {i} of 6" in t and meta["report_id"] in t


def test_only_games_actually_finished_are_shown(client, world):
    setup_data()
    code, h = tubes_student(client, world)
    client.post("/api/games/BAZAAR_BOSS/start", headers=h)                      # started but not finished
    meta = generate(client, code, h).get_json()
    txt = pages(download(client, meta["report_id"], h).data)
    assert "1 of 4" in txt[1] and "Started but not finished (not included): Bazaar Boss" in txt[1]
    assert "Test Tube Color Sorter" in txt[2]
    for other in ("Super Algebrawl", "Bazaar Boss", "Newsroom Rush"):
        assert other not in txt[2] and other not in txt[0], other               # no data for games that were not played
    assert "Not explored yet" in txt[1]
    snap = StudentReport.query.one().snapshot
    assert [g["game_id"] for g in snap["games"]] == ["TEST_TUBE_COLOR_SORTER"]


def test_unmeasured_skills_say_not_enough_data_instead_of_a_number(client, world):
    setup_data()
    code, h = tubes_student(client, world)
    meta = generate(client, code, h).get_json()
    t4 = pages(download(client, meta["report_id"], h).data)[3]
    assert "Not enough data yet:" in t4 and "Mathematical Reasoning" in t4.split("Not enough data yet:")[1]
    snap = StudentReport.query.one().snapshot
    sk = {s["skill"]: s for s in snap["skills"]}
    assert sk["mathematical_reasoning"]["score"] is None and sk["communication"]["score"] is None
    assert sk["planning"]["score"] is not None
    for placeholder in ("Lorem", "Sample", "TODO", "XXX"):
        assert all(placeholder not in t for t in pages(download(client, meta["report_id"], h).data))


def test_every_number_in_the_report_comes_from_saved_records(client, world):
    setup_data()
    code, h = all_four(client, world)
    meta = generate(client, code, h).get_json()
    snap = StudentReport.query.one().snapshot
    cats = {c.skill_key: c for c in SkillCategory.query}
    saved = {c.skill_key: SkillScore.query.filter_by(student_id=StudentReport.query.one().student_id, skill_id=c.id).one().score
             for c in cats.values()}
    for s in snap["skills"]:
        assert (s["score"] is None and saved[s["skill"]] is None) or round(saved[s["skill"]], 1) == s["score"]
    recs = CareerRecommendation.query.order_by(CareerRecommendation.match_score.desc()).all()
    assert [c["profession"] for c in snap["careers"]] == [r.explanation["profession"] for r in recs]
    assert [c["match_score"] for c in snap["careers"]] == [r.explanation["match_score"] for r in recs]
    txt = pages(download(client, meta["report_id"], h).data)
    top = snap["careers"][0]
    assert top["profession"] in txt[4] and f"{top['match_score']:.0f}%" in txt[4]
    best = max((s for s in snap["skills"] if s["score"] is not None), key=lambda s: s["score"])
    assert best["name"] in txt[3] and f"{best['score']:.0f}" in txt[3]


def test_all_four_games_appear_with_career_ideas_and_the_required_cautions(client, world):
    setup_data()
    code, h = all_four(client, world)
    meta = generate(client, code, h).get_json()
    txt = pages(download(client, meta["report_id"], h).data)
    assert len(txt) == 6 and "4 of 4" in txt[1]
    for g in ("Test Tube Color Sorter", "Super Algebrawl", "Bazaar Boss", "Newsroom Rush"):
        assert g in txt[2], g
    assert "Games completed" in txt[1] and "Average response time" in txt[1] and "Overall game progress" in txt[1]
    assert "Strong areas" in txt[4] and "Developing areas" in txt[4] and "Careers to explore" in txt[4]
    assert "do not predict career success" in txt[4].replace("\n", " ") and "No stream limits" in txt[4].replace("\n", " ")
    assert 3 <= len(StudentReport.query.one().snapshot["careers"]) <= 5
    t6 = " ".join(txt[5].split())
    for needed in ("Personal improvement plan", "Teacher comments", "Parent / guardian and teacher notes", "Assessment methodology",
                   "Important limitations", "Report verification", meta["verification_code"], meta["report_id"], "Verification status"):
        assert needed in t6, needed
    assert "Decisions you made" in txt[3] or "decisions you made" in txt[3]


def test_hints_are_disclosed_and_kept_out_of_the_accuracy_average(client, world):
    setup_data()
    code, h = make_student(client, world)
    play_tubes(client, h, 3)                                   # the helper uses no hints
    sid = client.post("/api/games/TEST_TUBE_COLOR_SORTER/start", headers=h).get_json()["session_id"]
    from test_analytics_api import play as play_with_hints
    play_with_hints(client, h, 2, hints=3)
    meta = generate(client, code, h).get_json()
    snap = StudentReport.query.one().snapshot
    tube = snap["games"][0]
    assert tube["extras"] == [{"label": "Hints used", "value": "6"}] and tube["accuracy"]["assisted"] is True
    assert snap["overview"]["avg_accuracy"] is None and snap["overview"]["accuracy_games"] == 0
    t3 = " ".join(pages(download(client, meta["report_id"], h).data)[2].split())
    assert "(with hints)" in t3 and "Hints used: 6" in t3 and "hints lower the reasoning scores" in t3


def test_improvement_since_the_previous_attempt_is_shown_only_when_it_exists(client, world):
    setup_data()
    code, h = make_student(client, world)
    play_tubes(client, h, 3)
    first = generate(client, code, h).get_json()
    assert StudentReport.query.one().snapshot["games"][0]["improvement"] is None
    assert "play again to see how you improve" in " ".join(pages(download(client, first["report_id"], h).data)[2].split())
    play_tubes(client, h, 4)                                   # a second finished session
    second = generate(client, code, h).get_json()
    imp = StudentReport.query.filter_by(report_code=second["report_id"]).one().snapshot["games"][0]["improvement"]
    assert imp and set(imp) == {"label", "previous", "latest", "change"} and imp["change"] == round(imp["latest"] - imp["previous"], 1)
    assert "Since your previous attempt" in " ".join(pages(download(client, second["report_id"], h).data)[2].split())


# ---------------------------------------------------------------- storage, history, integrity
def test_report_row_history_private_storage_and_repeat_reports(client, world, tmp_path):
    setup_data()
    code, h = tubes_student(client, world)
    a = generate(client, code, h).get_json()
    b = generate(client, code, h).get_json()
    assert (a["report_id"], b["report_id"]) == (f"RPT-{code}-001", f"RPT-{code}-002") and a["verification_code"] != b["verification_code"]
    rows = StudentReport.query.order_by(StudentReport.id).all()
    assert len(rows) == 2 and rows[0].file_path == f"DYP/RPT-{code}-001.pdf" and not os.path.isabs(rows[0].file_path)
    assert (tmp_path / "reports" / "DYP" / f"RPT-{code}-002.pdf").exists()
    assert rows[0].generated_by == f"student:{code}" and rows[0].snapshot["student"]["student_id"] == code
    assert [r["report_id"] for r in client.get("/api/students/reports", headers=h).get_json()] == [b["report_id"], a["report_id"]]
    client.get(f"/api/reports/{a['report_id']}", headers=h)
    download(client, a["report_id"], h)
    actions = [(x.action, x.actor_role, x.actor_ref) for x in ReportHistory.query.filter_by(report_id=rows[0].id).order_by(ReportHistory.id)]
    assert actions == [("GENERATED", "student", code), ("VIEWED", "student", code), ("DOWNLOADED", "student", code)]
    assert client.get(f"/reports/{a['report_id']}.pdf").status_code == 404              # no public static route exists


def test_a_lost_pdf_is_rebuilt_exactly_from_the_stored_snapshot(client, world, tmp_path):
    setup_data()
    code, h = tubes_student(client, world)
    meta = generate(client, code, h).get_json()
    before = pages(download(client, meta["report_id"], h).data)
    (tmp_path / "reports" / "DYP" / f"{meta['report_id']}.pdf").unlink()
    again = download(client, meta["report_id"], h)
    assert again.status_code == 200 and pages(again.data) == before and len(before) == 6


def test_snapshot_fingerprint_and_public_verification(client, world):
    setup_data()
    code, h = tubes_student(client, world)
    meta = generate(client, code, h).get_json()
    row = StudentReport.query.one()
    assert row.snapshot["integrity"] == integrity_hash(row.snapshot)
    v = client.get(f"/api/reports/verify/{meta['verification_code']}")                   # no login needed
    assert v.status_code == 200 and v.get_json()["valid"] is True
    body = json.dumps(v.get_json())
    for private in ("Ritesh", code, "DYP", "International", "Test Tube", row.report_code):
        assert private not in body, private                                              # the public page reveals no student data
    assert set(v.get_json()) == {"valid", "issuer", "issued_on", "data_fingerprint", "message"}
    assert v.get_json()["data_fingerprint"] == row.snapshot["integrity"][:24]
    assert client.get(f"/api/reports/verify/{meta['verification_code'].lower()}").status_code == 200   # forgiving about case
    nope = client.get("/api/reports/verify/GS-AAAA-BBBB-CCCC")
    assert nope.status_code == 404 and nope.get_json() == {"valid": False}
    txt = " ".join(pages(download(client, meta["report_id"], h).data)[5].split())
    assert row.snapshot["integrity"][:24] in txt and "http://localhost:5173/verify/" + meta["verification_code"] in txt
    # a record that was altered after issue no longer verifies
    snap = dict(row.snapshot)
    snap["student"] = {**snap["student"], "name": "Someone Else"}
    row.snapshot = snap
    db.session.commit()
    tampered = client.get(f"/api/reports/verify/{meta['verification_code']}").get_json()
    assert tampered["valid"] is False and "does not match" in tampered["message"]


def test_the_pdf_is_the_same_every_time_it_is_rendered_from_one_snapshot(client, world, tmp_path):
    from app.reports.pdf import render_report
    setup_data()
    code, h = tubes_student(client, world)
    generate(client, code, h)
    snap = StudentReport.query.one().snapshot
    out = []
    for i in range(2):
        path = tmp_path / f"r{i}.pdf"
        render_report(snap, path, "http://localhost:5173")
        out.append(pages(path.read_bytes()))
    assert out[0] == out[1] and len(out[0]) == 6


# ---------------------------------------------------------------- who may do what
def test_students_cannot_touch_each_others_reports(client, world):
    setup_data()
    a_code, a = tubes_student(client, world, roll=1)
    b_code, b = tubes_student(client, world, roll=2, name="Sneha Patil")
    meta = generate(client, a_code, a).get_json()
    assert generate(client, a_code, b).status_code == 404                                # cannot make a report for someone else
    assert client.get(f"/api/reports/{meta['report_id']}", headers=b).status_code == 404
    assert download(client, meta["report_id"], b).status_code == 404
    assert client.get("/api/students/reports", headers=b).get_json() == []
    assert client.get(f"/api/reports/{meta['report_id']}").status_code == 401
    assert download(client, meta["report_id"], {}).status_code == 401
    assert client.post(f"/api/reports/generate/{a_code}").status_code == 401
    assert client.get("/api/students/reports").status_code == 401


def test_teachers_see_only_reports_of_their_assigned_students(client, world):
    setup_data()
    code, h = tubes_student(client, world)
    mine = auth(client, "teacher", world["teacher_id"], "Teach1234")
    other = second_teacher(client, world)
    meta = generate(client, code, mine).get_json()                                       # a teacher can generate for their student
    assert meta["report_id"] and StudentReport.query.one().generated_by == f"teacher:{world['teacher_id']}"
    assert client.get(f"/api/reports/{meta['report_id']}", headers=mine).status_code == 200
    d = download(client, meta["report_id"], mine)
    assert d.status_code == 200 and len(pages(d.data)) == 6
    for blocked in (client.get(f"/api/reports/{meta['report_id']}", headers=other), download(client, meta["report_id"], other),
                    generate(client, code, other)):
        assert blocked.status_code == 404
    assert [r["report_id"] for r in client.get("/api/teachers/reports", headers=mine).get_json()] == [meta["report_id"]]
    assert client.get(f"/api/teachers/reports?student_id={code}", headers=mine).get_json()[0]["report_id"] == meta["report_id"]
    assert client.get("/api/teachers/reports", headers=other).get_json() == []
    assert client.get(f"/api/teachers/reports?student_id={code}", headers=other).status_code == 404
    assert client.get("/api/teachers/reports", headers=h).status_code == 403                # a student cannot use the teacher list
    assert client.get("/api/students/reports", headers=mine).status_code == 403
    # the student is told a report was made for them
    note = Notification.query.filter_by(recipient_role="student").one()
    assert meta["report_id"] in note.message


def test_admin_can_generate_and_download_any_report(client, world):
    setup_data()
    code, h = tubes_student(client, world)
    meta = generate(client, code, world["admin"]).get_json()
    assert download(client, meta["report_id"], world["admin"]).status_code == 200


def test_teacher_comment_rules_and_it_appears_on_page_six(client, world):
    setup_data()
    code, h = tubes_student(client, world)
    mine = auth(client, "teacher", world["teacher_id"], "Teach1234")
    assert generate(client, code, h, teacher_comment="Great effort").status_code == 403    # students cannot write teacher comments
    assert generate(client, code, mine, teacher_comment="x" * 1001).status_code == 400
    assert generate(client, code, mine, teacher_comment=123).status_code == 400
    assert StudentReport.query.count() == 0
    ok = generate(client, code, mine, teacher_comment="  Keep practising planning. Well done!  ").get_json()
    assert ok["has_teacher_comment"] is True
    t6 = " ".join(pages(download(client, ok["report_id"], mine).data)[5].split())
    assert "Keep practising planning. Well done!" in t6 and "No teacher comment has been added yet." not in t6
    plain = generate(client, code, h).get_json()
    assert plain["has_teacher_comment"] is False
    assert "No teacher comment has been added yet." in " ".join(pages(download(client, plain["report_id"], h).data)[5].split())


# ---------------------------------------------------------------- hostile and unusual text
def test_typed_markup_is_printed_as_text_never_interpreted(client, world):
    setup_data()
    evil = "<img src='C:/Windows/win.ini'> <b>X</b> & <font name=\"Courier\">y</font>"
    code, h = tubes_student(client, world, name=evil)
    mine = auth(client, "teacher", world["teacher_id"], "Teach1234")
    meta = generate(client, code, mine, teacher_comment="<img src='http://example.com/a.png'> <b>hello</b>").get_json()
    txt = pages(download(client, meta["report_id"], h).data)
    assert len(txt) == 6
    assert "<img src='C:/Windows/win.ini'>" in " ".join(txt[0].split()) and "<b>X</b>" in " ".join(txt[0].split())
    assert "<img src='http://example.com/a.png'> <b>hello</b>" in " ".join(txt[5].split())


def test_non_latin_names_do_not_break_report_generation(client, world):
    setup_data()
    name = "\u0930\u093f\u0924\u0947\u0936 \u0924\u0941\u0930\u0947"            # a Devanagari name
    code, h = tubes_student(client, world, name=name)
    meta = generate(client, code, h).get_json()
    pdf = download(client, meta["report_id"], h)
    assert pdf.status_code == 200 and len(pages(pdf.data)) == 6
    assert StudentReport.query.one().snapshot["student"]["name"] == name
    if fonts.ensure_fonts():                                                    # a Unicode font is installed: no placeholder marks
        assert "????" not in pages(pdf.data)[0]


def test_unplayed_student_cannot_view_someone_elses_code_by_guessing(client, world):
    setup_data()
    a_code, a = tubes_student(client, world, roll=1)
    meta = generate(client, a_code, a).get_json()
    for guess in (meta["report_id"].replace("001", "002"), "RPT-DYP-STU-0099-001", "../../etc/passwd", "RPT-"):
        assert client.get(f"/api/reports/{guess}", headers=a).status_code == 404
        assert download(client, guess, a).status_code == 404
