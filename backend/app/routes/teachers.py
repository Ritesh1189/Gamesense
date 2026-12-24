"""Teachers: self-registration, class joining, and a view of their own students' progress.

A teacher only ever sees students in divisions they are assigned to (same rule as analytics/reports).
Registration needs the school code; classes are then joined with their invitation codes.
"""
from collections import defaultdict

from flask import Blueprint, jsonify, request
from flask_jwt_extended import get_jwt_identity
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError

from ..authentication.guards import audit, roles_required
from ..extensions import bcrypt, db, limiter
from ..models import (AuditLog, Division, Game, GameParameterResult, GameSession, GameplayEvent, School, SchoolClass,
                      SkillCategory, SkillScore, Student, StudentReport, Teacher, TeacherClassAssignment)
from ..scoring import config as C
from ..services import ids
from ..validation.rules import ValidationError, check_email, check_password, require
from .analytics import DISCLAIMER, _careers, _interests, _skills, _visible_student
from .reports import _meta as _report_meta

bp = Blueprint("teachers", __name__, url_prefix="/api/teachers")


@bp.errorhandler(ValidationError)
def _bad(e):
    return jsonify(error="validation", errors=e.errors), 400


def _me():
    return db.session.get(Teacher, int(get_jwt_identity()))


def _divisions(teacher_id):
    return (Division.query.join(TeacherClassAssignment, TeacherClassAssignment.division_id == Division.id)
            .filter(TeacherClassAssignment.teacher_id == teacher_id).all())


def _label(d):
    return f"Class {d.school_class.grade}-{d.name} ({d.school_class.academic_year})"


@bp.post("/register")
@limiter.limit("10 per hour")
def register():
    """Create a teacher account for an active school (identified by its school code)."""
    d = request.get_json(silent=True) or {}
    v = require(d, ["school_code", "name", "email", "password"])
    check_email(v["email"])
    check_password(v["password"])
    if len(v["name"]) < 2 or len(v["name"]) > 120:
        raise ValidationError({"name": "2 to 120 characters"})
    school = School.query.filter_by(code=str(v["school_code"]).upper(), is_active=True).first()
    if not school:
        return jsonify(error="school not found"), 404
    email = v["email"].lower()
    if Teacher.query.filter(Teacher.school_id == school.id, func.lower(Teacher.email) == email).first():
        return jsonify(error="validation", errors={"email": "a teacher with this email already exists at this school"}), 409
    teacher = Teacher(teacher_code=ids.next_teacher_code(school.id), school_id=school.id, name=v["name"], email=email,
                      password_hash=bcrypt.generate_password_hash(v["password"]).decode())
    db.session.add(teacher)
    db.session.flush()
    joined = []
    for code in d.get("class_codes") or []:     # optional: class invitation codes to join straight away
        div = Division.query.filter_by(invite_code=str(code).strip().upper()).first()
        if div and div.school_class.school_id == school.id:
            db.session.add(TeacherClassAssignment(teacher_id=teacher.id, division_id=div.id))
            joined.append(_label(div))
    db.session.add(AuditLog(actor_role="teacher", actor_ref=teacher.teacher_code, action="TEACHER_REGISTERED",
                            target=teacher.teacher_code))
    db.session.commit()
    return jsonify(teacher_id=teacher.teacher_code, classes_joined=joined), 201


@bp.get("/classes")
@roles_required("teacher")
def my_classes():
    out = []
    for dv in _divisions(int(get_jwt_identity())):
        out.append({"division_id": dv.id, "label": _label(dv), "grade": dv.school_class.grade, "division": dv.name,
                    "invite_code": dv.invite_code, "students": Student.query.filter_by(division_id=dv.id).count()})
    return jsonify(sorted(out, key=lambda c: (c["grade"], c["division"])))


@bp.post("/classes/join")
@limiter.limit("30 per hour")
@roles_required("teacher")
def join_class():
    t = _me()
    code = str((request.get_json(silent=True) or {}).get("invite_code") or "").strip().upper()
    div = Division.query.filter_by(invite_code=code).first() if code else None
    if not div or div.school_class.school_id != t.school_id:
        return jsonify(error="no class at your school has that invitation code"), 404
    db.session.add(TeacherClassAssignment(teacher_id=t.id, division_id=div.id))
    try:
        db.session.flush()
    except IntegrityError:
        db.session.rollback()
        return jsonify(error="you already teach this class"), 409
    audit("TEACHER_JOINED_CLASS", t.teacher_code, {"division_id": div.id})
    db.session.commit()
    return jsonify(message="joined", label=_label(div)), 201


@bp.get("/overview")
@roles_required("teacher")
def overview():
    """Every student in the teacher's classes with a progress snapshot, plus class totals."""
    t = _me()
    divs = {d.id: d for d in _divisions(t.id)}
    students = Student.query.filter(Student.division_id.in_(list(divs) or [-1])).order_by(Student.division_id, Student.roll_number).all()
    sids = [s.id for s in students] or [-1]

    sessions = defaultdict(list)
    for s in GameSession.query.filter(GameSession.student_id.in_(sids)):
        sessions[s.student_id].append(s)
    skill_rows = defaultdict(list)
    names = {c.id: c.name for c in SkillCategory.query}
    for r in SkillScore.query.filter(SkillScore.student_id.in_(sids), SkillScore.scoring_version == C.SCORING_VERSION):
        if r.score is not None:
            skill_rows[r.student_id].append((r.score, names.get(r.skill_id, "")))
    reports = dict(db.session.query(StudentReport.student_id, func.count(StudentReport.id))
                   .filter(StudentReport.student_id.in_(sids)).group_by(StudentReport.student_id).all())
    hints = dict(db.session.query(GameplayEvent.student_id, func.count(GameplayEvent.id))
                 .filter(GameplayEvent.student_id.in_(sids), GameplayEvent.event_type == "HINT_USED")
                 .group_by(GameplayEvent.student_id).all())

    rows = []
    for st in students:
        ss = sessions.get(st.id, [])
        done = [x for x in ss if x.status == "COMPLETED"]
        stamps = [x.completed_at or x.started_at for x in ss]
        sk = sorted(skill_rows.get(st.id, []), reverse=True)
        rows.append({
            "student_id": st.student_code, "name": st.full_name, "roll_number": st.roll_number,
            "class": divs[st.division_id].school_class.grade, "division": divs[st.division_id].name,
            "active": st.is_active, "games_played": len({x.game_id for x in ss}), "sessions": len(ss),
            "sessions_completed": len(done), "last_active": max(stamps).isoformat() if stamps else None,
            "skills_measured": len(sk), "top_skill": {"name": sk[0][1], "score": round(sk[0][0], 1)} if sk else None,
            "reports": reports.get(st.id, 0), "hints_used": hints.get(st.id, 0)})
    total_games = Game.query.filter_by(is_active=True).count()
    return jsonify(
        teacher={"teacher_id": t.teacher_code, "name": t.name, "school": t.school.name},
        classes=[{"division_id": d.id, "label": _label(d)} for d in divs.values()],
        totals={"students": len(rows), "started": sum(1 for r in rows if r["sessions"]),
                "not_started": sum(1 for r in rows if not r["sessions"]),
                "completed_a_game": sum(1 for r in rows if r["sessions_completed"]),
                "reports": sum(r["reports"] for r in rows), "games_available": total_games},
        students=rows)


@bp.get("/students/<code>")
@roles_required("teacher")
def student_detail(code):
    """Everything GameSense knows about one student of this teacher's classes."""
    st = _visible_student(code)
    if not st:
        return jsonify(error="not found"), 404
    games = {g.id: g for g in Game.query}
    hint_by_session = dict(db.session.query(GameplayEvent.session_id, func.count(GameplayEvent.id))
                           .filter(GameplayEvent.student_id == st.id, GameplayEvent.event_type == "HINT_USED")
                           .group_by(GameplayEvent.session_id).all())
    events_by_session = dict(db.session.query(GameplayEvent.session_id, func.count(GameplayEvent.id))
                             .filter(GameplayEvent.student_id == st.id).group_by(GameplayEvent.session_id).all())
    history, per_game = [], {}
    for s in GameSession.query.filter_by(student_id=st.id).order_by(GameSession.started_at.desc()).limit(200):
        g = games[s.game_id]
        end = s.completed_at
        history.append({"game": g.name, "game_id": g.game_key, "status": s.status, "started_at": s.started_at.isoformat(),
                        "completed_at": end.isoformat() if end else None,
                        "minutes": round((end - s.started_at).total_seconds() / 60, 1) if end else None,
                        "events": events_by_session.get(s.id, 0), "hints": hint_by_session.get(s.id, 0)})
        entry = per_game.setdefault(g.game_key, {"game_id": g.game_key, "name": g.name, "stream": g.stream,
                                                 "sessions": 0, "completed": 0, "latest": None, "parameters": []})
        entry["sessions"] += 1
        if s.status == "COMPLETED":
            entry["completed"] += 1
            if entry["latest"] is None:      # sessions are newest first
                entry["latest"] = s.id
    for entry in per_game.values():
        if entry["latest"]:
            for r in GameParameterResult.query.filter_by(session_id=entry["latest"], scoring_version=C.SCORING_VERSION).order_by(GameParameterResult.id):
                entry["parameters"].append({"parameter": r.parameter_key, "raw": r.raw_value, "score": r.normalized_score})
        entry.pop("latest")
    reps = StudentReport.query.filter_by(student_id=st.id).order_by(StudentReport.id.desc()).limit(50).all()
    return jsonify(
        student={"student_id": st.student_code, "name": st.full_name, "roll_number": st.roll_number,
                 "class": st.division.school_class.grade, "division": st.division.name, "school": st.school.name,
                 "education_board": st.education_board, "active": st.is_active,
                 "registered_at": st.created_at.isoformat(), "guardian_contact": st.guardian_contact,
                 "consent_given": st.consent_given},
        games=list(per_game.values()), history=history, skills=_skills(st), careers=_careers(st),
        stated_interests=_interests(st), reports=[_report_meta(r) for r in reps], disclaimer=DISCLAIMER)
