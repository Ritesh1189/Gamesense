from datetime import datetime, timezone

from flask import Blueprint, jsonify, request
from flask_jwt_extended import get_jwt_identity
from sqlalchemy.exc import IntegrityError

from ..authentication.guards import roles_required
from ..extensions import bcrypt, db, limiter
from ..models import Division, School, SchoolClass, Student, Teacher, TeacherClassAssignment
from ..services import ids
from ..validation.rules import ValidationError, check_board, check_password, require

bp = Blueprint("students", __name__, url_prefix="/api/students")


@bp.errorhandler(ValidationError)
def _bad(e):
    return jsonify(error="validation", errors=e.errors), 400


def _profile(s: Student) -> dict:
    return {"student_id": s.student_code, "name": s.full_name, "roll_number": s.roll_number,
            "class": s.division.school_class.grade, "division": s.division.name,
            "school": s.school.name, "school_code": s.school.code, "district": s.school.district,
            "taluka": s.school.taluka, "city": s.school.city, "state": s.school.state,
            "education_board": s.education_board}


@bp.post("/register")
@limiter.limit("20 per hour")
def register():
    """Validates the school, the class/division and the school-issued invitation before creating
    the student. District/city/state come from the school record so they cannot be spoofed."""
    d = request.get_json(silent=True) or {}
    v = require(d, ["name", "roll_number", "grade", "division", "school_code", "education_board", "password"])
    check_password(v["password"])
    check_board(v["education_board"])
    if not d.get("consent"):
        raise ValidationError({"consent": "school/guardian consent is required"})
    if not isinstance(v["roll_number"], int) or v["roll_number"] < 1:
        raise ValidationError({"roll_number": "must be a positive integer"})

    school = School.query.filter_by(code=v["school_code"].upper(), is_active=True).first()
    div = (Division.query.join(SchoolClass)
           .filter(SchoolClass.school_id == (school.id if school else -1),
                   SchoolClass.grade == v["grade"], Division.name == v["division"].upper())
           .order_by(SchoolClass.academic_year.desc()).first())
    if not school or not div:
        return jsonify(error="school or class not found"), 404

    invite, teacher_code = d.get("invite_code"), d.get("teacher_id")
    ok = False
    if invite:
        ok = invite == div.invite_code
    elif teacher_code:
        ok = (TeacherClassAssignment.query.join(Teacher)
              .filter(Teacher.teacher_code == teacher_code, TeacherClassAssignment.division_id == div.id).first()
              is not None)
    if not ok:
        return jsonify(error="invalid class invitation or teacher ID"), 403

    student = Student(student_code=ids.next_student_code(school.id), school_id=school.id,
                      division_id=div.id, full_name=v["name"], roll_number=v["roll_number"],
                      education_board=v["education_board"], consent_given=True,
                      consent_at=datetime.now(timezone.utc),
                      password_hash=bcrypt.generate_password_hash(v["password"]).decode())
    db.session.add(student)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()  # also rolls back the ID counter increment
        return jsonify(error="roll number already registered in this division"), 409
    return jsonify(student_id=student.student_code), 201


@bp.get("/profile")
@roles_required("student")
def get_profile():
    return jsonify(_profile(db.get_or_404(Student, int(get_jwt_identity()))))


@bp.put("/profile")
@roles_required("student")
def update_profile():
    """Only non-identifying fields are editable; ID, class and school are admin-managed."""
    s = db.get_or_404(Student, int(get_jwt_identity()))
    d = request.get_json(silent=True) or {}
    if "name" in d:
        name = (d["name"] or "").strip()
        if not name or len(name) > 120:
            raise ValidationError({"name": "1-120 characters"})
        s.full_name = name
    if "education_board" in d:
        check_board(d["education_board"])
        s.education_board = d["education_board"]
    db.session.commit()
    return jsonify(_profile(s))
