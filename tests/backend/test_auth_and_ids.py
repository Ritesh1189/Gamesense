from app.extensions import db
from app.models import Student

from conftest import auth, login, student_payload


def test_school_code_generated_and_unique(client, world):
    assert world["teacher_id"] == "DYP-TEA-001"
    mk = lambda: client.post("/api/admin/schools", json={"name": "Delhi Institute of Science", "board": "CBSE"},
                             headers=world["admin"]).get_json()["code"]
    assert mk() == "DIS"
    assert mk() == "DIS2"  # same initials -> numeric suffix
    dup = client.post("/api/admin/schools", json={"name": "X", "board": "CBSE", "code": "DYP"}, headers=world["admin"])
    assert dup.status_code == 409


def test_student_registration_generates_permanent_sequential_ids(client, world):
    a = client.post("/api/students/register", json=student_payload(world))
    b = client.post("/api/students/register", json=student_payload(world, name="Sneha", roll_number=2))
    assert a.status_code == 201 and b.status_code == 201
    assert a.get_json()["student_id"] == "DYP-STU-0001"
    assert b.get_json()["student_id"] == "DYP-STU-0002"


def test_id_unaffected_by_class_change(client, world):
    sid = client.post("/api/students/register", json=student_payload(world)).get_json()["student_id"]
    s = Student.query.filter_by(student_code=sid).one()
    s.roll_number = 99  # a roll/class/division change must never touch the ID
    db.session.commit()
    assert Student.query.filter_by(student_code=sid).one().student_code == "DYP-STU-0001"


def test_duplicate_roll_in_division_rejected_and_no_id_wasted(client, world):
    client.post("/api/students/register", json=student_payload(world))
    r = client.post("/api/students/register", json=student_payload(world, name="Dup"))
    assert r.status_code == 409
    ok = client.post("/api/students/register", json=student_payload(world, roll_number=2))
    assert ok.get_json()["student_id"] == "DYP-STU-0002"  # rollback kept the sequence gap-free


def test_registration_requires_valid_invite_or_assigned_teacher(client, world):
    assert client.post("/api/students/register", json=student_payload(world, invite_code="WRONG")).status_code == 403
    p = student_payload(world, teacher_id=world["teacher_id"])
    del p["invite_code"]
    assert client.post("/api/students/register", json=p).status_code == 201


def test_registration_validation(client, world):
    assert client.post("/api/students/register", json=student_payload(world, password="short")).status_code == 400
    assert client.post("/api/students/register", json=student_payload(world, education_board="X")).status_code == 400
    assert client.post("/api/students/register", json=student_payload(world, consent=False)).status_code == 400
    assert client.post("/api/students/register", json=student_payload(world, school_code="NOPE")).status_code == 404


def test_login_success_and_redirects(client, world):
    client.post("/api/students/register", json=student_payload(world))
    r = login(client, "student", "DYP-STU-0001", "Student123")
    assert r.status_code == 200 and r.get_json()["redirect"] == "/student/welcome"
    assert login(client, "teacher", "DYP-TEA-001", "Teach1234").get_json()["redirect"] == "/teacher/dashboard"
    assert login(client, "admin", "admin", "Admin1234").get_json()["redirect"] == "/admin/dashboard"


def test_wrong_password_unknown_id_same_error(client, world):
    client.post("/api/students/register", json=student_payload(world))
    a = login(client, "student", "DYP-STU-0001", "WrongPass1")
    b = login(client, "student", "DYP-STU-9999", "WrongPass1")
    assert a.status_code == b.status_code == 401
    assert a.get_json() == b.get_json()  # no account enumeration


def test_passwords_are_hashed(client, world):
    client.post("/api/students/register", json=student_payload(world))
    s = Student.query.one()
    assert "Student123" not in s.password_hash and s.password_hash.startswith("$2")


def test_deactivated_account_blocked(client, world):
    client.post("/api/students/register", json=student_payload(world))
    s = Student.query.one()
    s.is_active = False
    db.session.commit()
    assert login(client, "student", "DYP-STU-0001", "Student123").status_code == 403


def test_role_restrictions(client, world):
    client.post("/api/students/register", json=student_payload(world))
    sh = auth(client, "student", "DYP-STU-0001", "Student123")
    th = auth(client, "teacher", "DYP-TEA-001", "Teach1234")
    assert client.get("/api/admin/students", headers=sh).status_code == 403
    assert client.get("/api/admin/students", headers=th).status_code == 403
    assert client.get("/api/admin/students").status_code == 401
    assert client.get("/api/students/profile", headers=th).status_code == 403
    assert client.get("/api/admin/students", headers=world["admin"]).status_code == 200


def test_profile_get_and_update(client, world):
    client.post("/api/students/register", json=student_payload(world))
    h = auth(client, "student", "DYP-STU-0001", "Student123")
    assert client.get("/api/students/profile", headers=h).get_json()["name"] == "Ritesh Ture"
    r = client.put("/api/students/profile", json={"name": "Ritesh T", "student_id": "HACK"}, headers=h)
    assert r.get_json()["name"] == "Ritesh T" and r.get_json()["student_id"] == "DYP-STU-0001"


def test_logout_revokes_token(client, world):
    client.post("/api/students/register", json=student_payload(world))
    h = auth(client, "student", "DYP-STU-0001", "Student123")
    assert client.post("/api/auth/logout", headers=h).status_code == 200
    assert client.get("/api/students/profile", headers=h).status_code == 401


def test_admin_actions_audited(client, world):
    from app.models import AuditLog
    actions = {a.action for a in AuditLog.query.all()}
    assert {"SCHOOL_CREATED", "DIVISION_CREATED", "TEACHER_CREATED", "TEACHER_ASSIGNED"} <= actions
