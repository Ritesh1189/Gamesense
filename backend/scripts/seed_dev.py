"""DEVELOPMENT ONLY: sets up everything needed to try GameSense locally.

Usage (from backend/, after `flask db upgrade`):   python scripts/seed_dev.py

Safe to re-run, and safe on a database that already has some of this data: each item is created only if it is
missing, so nothing is duplicated and nothing is overwritten. It makes sure these exist:
  * the four games with their levels, the skill catalogue and professions
  * a demo admin, school DYP, class 10-A with a class invitation code
  * a demo teacher assigned to class 10-A
Prints the logins. NEVER run this against a production database: it uses well-known passwords.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import create_app  # noqa: E402
from app.extensions import bcrypt, db  # noqa: E402
from app.models import AdminUser, Division, School, SchoolClass, Teacher, TeacherClassAssignment  # noqa: E402
from app.services import ids  # noqa: E402
from app.services.seed_games import seed_games  # noqa: E402
from app.services.seed_scoring import seed_scoring  # noqa: E402

ADMIN_PW, TEACHER_PW = "Admin12345", "Teacher12345"
TEACHER_EMAIL = "teacher@example.com"

app = create_app()
with app.app_context():
    seed_games()
    seed_scoring()
    created = []

    if not AdminUser.query.filter_by(username="admin").first():
        db.session.add(AdminUser(username="admin", email="admin@example.com",
                                 password_hash=bcrypt.generate_password_hash(ADMIN_PW).decode()))
        created.append("admin")

    school = School.query.filter_by(code="DYP").first()
    if not school:
        school = School(code="DYP", name="DYP International School", board="CBSE", district="Parbhani",
                        taluka="Parbhani", city="Parbhani", state="Maharashtra")
        db.session.add(school)
        db.session.flush()
        created.append("school DYP")

    klass = SchoolClass.query.filter_by(school_id=school.id, grade=10, academic_year="2026-2027").first()
    if not klass:
        klass = SchoolClass(school_id=school.id, grade=10, academic_year="2026-2027")
        db.session.add(klass)
        db.session.flush()
    div = Division.query.filter_by(class_id=klass.id, name="A").first()
    if not div:
        div = Division(class_id=klass.id, name="A", invite_code=ids.generate_invite_code())
        db.session.add(div)
        db.session.flush()
        created.append("class 10-A")

    teacher = Teacher.query.filter_by(school_id=school.id, email=TEACHER_EMAIL).first()
    if not teacher:
        teacher = Teacher(teacher_code=ids.next_teacher_code(school.id), school_id=school.id, name="Demo Teacher",
                          email=TEACHER_EMAIL, password_hash=bcrypt.generate_password_hash(TEACHER_PW).decode())
        db.session.add(teacher)
        db.session.flush()
        created.append("demo teacher")
    if not TeacherClassAssignment.query.filter_by(teacher_id=teacher.id, division_id=div.id).first():
        db.session.add(TeacherClassAssignment(teacher_id=teacher.id, division_id=div.id))
    db.session.commit()

    print("Games, skills and professions are up to date.")
    print("Newly created: " + (", ".join(created) if created else "nothing (everything already existed)"))
    print()
    print(f"Admin    : admin / {ADMIN_PW}")
    print(f"Teacher  : {teacher.teacher_code} / {TEACHER_PW}")
    print(f"School code DYP, class 10-A invitation code: {div.invite_code}")
    print("Students register themselves at /register using that school code and invitation code.")
