from flask import Blueprint, jsonify, request
from sqlalchemy.exc import IntegrityError

from ..authentication.guards import audit, roles_required
from ..extensions import bcrypt, db
from ..models import (Division, School, SchoolClass, Student, Teacher,
                      TeacherClassAssignment)
from ..models.org import BOARDS
from ..services import ids
from ..validation.rules import ValidationError, check_board, check_email, check_password, require

bp = Blueprint("admin", __name__, url_prefix="/api/admin")


@bp.errorhandler(ValidationError)
def _bad(e):
    return jsonify(error="validation", errors=e.errors), 400


@bp.post("/schools")
@roles_required("admin")
def create_school():
    d = request.get_json(silent=True) or {}
    v = require(d, ["name", "board"])
    check_board(v["board"])
    code = (d.get("code") or "").strip().upper() or ids.generate_school_code(v["name"])
    if School.query.filter_by(code=code).first():
        return jsonify(error="school code already exists"), 409
    school = School(code=code, name=v["name"], board=v["board"], district=d.get("district"),
                    taluka=d.get("taluka"), city=d.get("city"), state=d.get("state"))
    db.session.add(school)
    db.session.flush()
    audit("SCHOOL_CREATED", code)
    db.session.commit()
    return jsonify(id=school.id, code=school.code, name=school.name), 201


@bp.post("/schools/<code>/divisions")
@roles_required("admin")
def create_division(code):
    """Create (or reuse) a class for the year and add a division with a fresh invitation code."""
    school = School.query.filter_by(code=code).first_or_404()
    v = require(request.get_json(silent=True) or {}, ["grade", "division", "academic_year"])
    if v["grade"] not in (8, 9, 10):
        raise ValidationError({"grade": "must be 8, 9 or 10"})
    klass = SchoolClass.query.filter_by(school_id=school.id, grade=v["grade"],
                                        academic_year=v["academic_year"]).first()
    if not klass:
        klass = SchoolClass(school_id=school.id, grade=v["grade"], academic_year=v["academic_year"])
        db.session.add(klass)
        db.session.flush()
    div = Division(class_id=klass.id, name=v["division"].upper(), invite_code=ids.generate_invite_code())
    db.session.add(div)
    try:
        db.session.flush()
    except IntegrityError:
        db.session.rollback()
        return jsonify(error="division already exists"), 409
    audit("DIVISION_CREATED", f"{code}/{v['grade']}{div.name}")
    db.session.commit()
    return jsonify(id=div.id, invite_code=div.invite_code), 201


@bp.post("/teachers")
@roles_required("admin")
def create_teacher():
    d = request.get_json(silent=True) or {}
    v = require(d, ["school_code", "name", "email", "password"])
    check_email(v["email"])
    check_password(v["password"])
    school = School.query.filter_by(code=v["school_code"].upper(), is_active=True).first()
    if not school:
        return jsonify(error="unknown school"), 404
    teacher = Teacher(teacher_code=ids.next_teacher_code(school.id), school_id=school.id,
                      name=v["name"], email=v["email"],
                      password_hash=bcrypt.generate_password_hash(v["password"]).decode())
    db.session.add(teacher)
    db.session.flush()
    audit("TEACHER_CREATED", teacher.teacher_code)
    db.session.commit()
    return jsonify(teacher_id=teacher.teacher_code), 201


@bp.post("/teacher-assignments")
@roles_required("admin")
def assign_teacher():
    v = require(request.get_json(silent=True) or {}, ["teacher_id", "division_id"])
    teacher = Teacher.query.filter_by(teacher_code=v["teacher_id"]).first_or_404()
    div = db.session.get(Division, v["division_id"])
    # A teacher may only be assigned to divisions of their own school.
    if not div or div.school_class.school_id != teacher.school_id:
        return jsonify(error="division not in teacher's school"), 400
    db.session.add(TeacherClassAssignment(teacher_id=teacher.id, division_id=div.id))
    try:
        db.session.flush()
    except IntegrityError:
        db.session.rollback()
        return jsonify(error="already assigned"), 409
    audit("TEACHER_ASSIGNED", teacher.teacher_code, {"division_id": div.id})
    db.session.commit()
    return jsonify(message="assigned"), 201


@bp.get("/students")
@roles_required("admin")
def list_students():
    rows = Student.query.order_by(Student.student_code).limit(500).all()
    return jsonify([{"student_id": s.student_code, "name": s.full_name, "roll_number": s.roll_number,
                     "class": s.division.school_class.grade, "division": s.division.name,
                     "school": s.school.code, "active": s.is_active} for s in rows])


# ---------------------------------------------------------------- scoring configuration
def _valid_param_key(key):
    """'<GAME>.<parameter>' naming a parameter that is actually scored."""
    from ..scoring.config import GAME_RULES
    game, _, param = str(key).partition(".")
    rule = GAME_RULES.get(game, {}).get(param)
    return bool(rule) and rule[0] != "informational"


def _num(w):
    return isinstance(w, (int, float)) and not isinstance(w, bool) and 0 < w <= 100


@bp.get("/scoring-config")
@roles_required("admin")
def get_scoring_config():
    from ..models import Profession, SkillCategory
    from ..scoring.config import SCORING_VERSION
    skills = SkillCategory.query.order_by(SkillCategory.id).all()
    names = {c.id: c.skill_key for c in skills}
    return jsonify(
        scoring_version=SCORING_VERSION,
        skills={c.skill_key: c.parameter_weights for c in skills},
        professions={p.name: {names[w.skill_id]: w.weight for w in p.skill_weights} for p in Profession.query.order_by(Profession.id)})


@bp.put("/scoring-config")
@roles_required("admin")
def update_scoring_config():
    """Edit skill->parameter weights and profession->skill weights without touching code.
    Provided skills/professions have their weight maps replaced; others are untouched.
    Pass "rescore": true to recompute every student immediately."""
    from ..models import Profession, ProfessionSkillWeight, SkillCategory
    from ..scoring.engine import rescore_student
    d = request.get_json(silent=True) or {}
    errors, skills, profs = {}, d.get("skills") or {}, d.get("professions") or {}
    if not isinstance(skills, dict) or not isinstance(profs, dict) or not (skills or profs):
        raise ValidationError({"body": "provide 'skills' and/or 'professions'"})
    cats = {c.skill_key: c for c in SkillCategory.query}
    for sk, weights in skills.items():
        if sk not in cats or not isinstance(weights, dict):
            errors[f"skills.{sk}"] = "unknown skill or bad weights"
            continue
        for k, w in weights.items():
            if not _valid_param_key(k) or not _num(w):
                errors[f"skills.{sk}.{k}"] = "need a scored '<GAME>.<parameter>' and a weight in (0, 100]"
    pmap = {p.name: p for p in Profession.query}
    for name, weights in profs.items():
        if name not in pmap or not isinstance(weights, dict) or not weights:
            errors[f"professions.{name}"] = "unknown profession or empty weights"
            continue
        for k, w in weights.items():
            if k not in cats or not _num(w):
                errors[f"professions.{name}.{k}"] = "need a known skill and a weight in (0, 100]"
    if errors:
        raise ValidationError(errors)

    for sk, weights in skills.items():
        cats[sk].parameter_weights = dict(weights)
    for name, weights in profs.items():
        ProfessionSkillWeight.query.filter_by(profession_id=pmap[name].id).delete()
        for k, w in weights.items():
            db.session.add(ProfessionSkillWeight(profession_id=pmap[name].id, skill_id=cats[k].id, weight=float(w)))
    audit("SCORING_CONFIG_UPDATED", details={"skills": sorted(skills), "professions": sorted(profs)})
    db.session.commit()
    if d.get("rescore"):
        for st in Student.query.all():
            rescore_student(st.id)
    return jsonify(message="updated", rescored=bool(d.get("rescore")))
