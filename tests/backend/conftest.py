import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "backend"))

from app import create_app  # noqa: E402
from app.extensions import bcrypt, db  # noqa: E402
from app.models import AdminUser  # noqa: E402
from config import TestConfig  # noqa: E402


@pytest.fixture()
def app(tmp_path):
    app = create_app(TestConfig)
    app.config["REPORT_DIR"] = str(tmp_path / "reports")   # each test writes PDFs into its own temp folder
    with app.app_context():
        db.create_all()
        db.session.add(AdminUser(username="admin", email="a@x.com",
                                 password_hash=bcrypt.generate_password_hash("Admin1234").decode()))
        db.session.commit()
        yield app
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def client(app):
    return app.test_client()


def login(client, role, ident, password):
    field = {"student": "student_id", "teacher": "teacher_id", "admin": "username"}[role]
    return client.post(f"/api/auth/{role}/login", json={field: ident, "password": password})


def auth(client, role, ident, password):
    token = login(client, role, ident, password).get_json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture()
def world(client):
    """School DYP with division 10-A, one teacher assigned to it."""
    h = auth(client, "admin", "admin", "Admin1234")
    client.post("/api/admin/schools", json={"name": "DYP International", "board": "CBSE", "code": "DYP",
                                            "district": "Parbhani", "city": "Parbhani", "state": "MH"}, headers=h)
    div = client.post("/api/admin/schools/DYP/divisions",
                      json={"grade": 10, "division": "A", "academic_year": "2026-2027"}, headers=h).get_json()
    t = client.post("/api/admin/teachers", json={"school_code": "DYP", "name": "T One",
                                                 "email": "t@x.com", "password": "Teach1234"}, headers=h).get_json()
    client.post("/api/admin/teacher-assignments",
                json={"teacher_id": t["teacher_id"], "division_id": div["id"]}, headers=h)
    return {"admin": h, "invite": div["invite_code"], "teacher_id": t["teacher_id"], "division_id": div["id"]}


def student_payload(world, **over):
    p = {"name": "Ritesh Ture", "roll_number": 1, "grade": 10, "division": "A", "school_code": "DYP",
         "education_board": "CBSE", "password": "Student123", "invite_code": world["invite"], "consent": True}
    p.update(over)
    return p
