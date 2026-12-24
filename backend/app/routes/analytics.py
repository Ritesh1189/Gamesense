"""Read-only analytics: skills, career suggestions and per-game summaries."""
from flask import Blueprint, jsonify
from flask_jwt_extended import get_jwt, get_jwt_identity

from ..authentication.guards import roles_required
from ..extensions import db
from ..models import (CareerRecommendation, Game, GameParameterResult, GameSession, SkillCategory,
                      SkillScore, Student, StudentInterest, Teacher, TeacherClassAssignment)
from ..scoring import config as C
from ..scoring.engine import NOT_ENOUGH

bp = Blueprint("analytics", __name__, url_prefix="/api/analytics")

DISCLAIMER = ("Career matches are exploration ideas based on how your gameplay compares with assumed "
              "profession profiles. They are not aptitude scores and do not predict career success. "
              "Your interests matter as much as your game results, and no stream limits your options.")


def _visible_student(code):
    """Student the caller may see, else None (callers answer 404 so IDs cannot be probed)."""
    claims, uid = get_jwt(), int(get_jwt_identity())
    student = Student.query.filter_by(student_code=code).first()
    if not student:
        return None
    role = claims["role"]
    if role == "admin":
        return student
    if role == "student":
        return student if student.id == uid else None
    teacher = db.session.get(Teacher, uid)
    assigned = {a.division_id for a in TeacherClassAssignment.query.filter_by(teacher_id=uid)}
    ok = teacher and teacher.is_active and student.school_id == teacher.school_id and student.division_id in assigned
    return student if ok else None


def _skills(student):
    rows = {r.skill_id: r for r in SkillScore.query.filter_by(student_id=student.id, scoring_version=C.SCORING_VERSION)}
    out = []
    for c in SkillCategory.query.order_by(SkillCategory.id):
        r = rows.get(c.id)
        score = r.score if r else None
        out.append({"skill": c.skill_key, "name": c.name, "stream": c.stream, "score": score,
                    "label": None if score is not None else NOT_ENOUGH,
                    "evidence_count": r.evidence_count if r else 0,
                    "measurable_yet": bool(c.parameter_weights)})
    return out


def _careers(student):
    recs = (CareerRecommendation.query.filter_by(student_id=student.id, scoring_version=C.SCORING_VERSION)
            .order_by(CareerRecommendation.match_score.desc()).all())
    return [r.explanation for r in recs]


def _interests(student):
    return [i.interest for i in StudentInterest.query.filter_by(student_id=student.id)]


def _guard(code):
    student = _visible_student(code)
    return (student, None) if student else (None, (jsonify(error="not found"), 404))


@bp.get("/skills/<code>")
@roles_required("student", "teacher", "admin")
def skills(code):
    student, err = _guard(code)
    if err:
        return err
    return jsonify(student_id=code, skills=_skills(student))


@bp.get("/careers/<code>")
@roles_required("student", "teacher", "admin")
def careers(code):
    student, err = _guard(code)
    if err:
        return err
    return jsonify(student_id=code, careers=_careers(student), stated_interests=_interests(student),
                   disclaimer=DISCLAIMER)


@bp.get("/student/<code>")
@roles_required("student", "teacher", "admin")
def student_summary(code):
    student, err = _guard(code)
    if err:
        return err
    games = []
    for g in Game.query.order_by(Game.id):
        sessions = GameSession.query.filter_by(student_id=student.id, game_id=g.id).all()
        if not sessions:
            continue  # never show data for games that were not played
        done = [s for s in sessions if s.status == "COMPLETED"]
        entry = {"game_id": g.game_key, "name": g.name, "stream": g.stream,
                 "sessions": len(sessions), "sessions_completed": len(done), "parameters": []}
        if done:
            latest = max(done, key=lambda s: (s.completed_at, s.id))
            for r in GameParameterResult.query.filter_by(session_id=latest.id, scoring_version=C.SCORING_VERSION).order_by(GameParameterResult.id):
                entry["parameters"].append({"parameter": r.parameter_key, "raw": r.raw_value,
                                            "score": r.normalized_score,
                                            "label": None if r.raw_value is not None else NOT_ENOUGH})
        games.append(entry)
    return jsonify(student_id=code, name=student.full_name, games=games, skills=_skills(student),
                   careers=_careers(student), stated_interests=_interests(student), disclaimer=DISCLAIMER)


@bp.get("/game/<game_key>")
@roles_required("teacher", "admin")
def game_summary(game_key):
    """Per-game picture for the caller's own students (teacher) or everyone (admin)."""
    game = Game.query.filter_by(game_key=game_key).first_or_404()
    claims, uid = get_jwt(), int(get_jwt_identity())
    q = Student.query
    if claims["role"] == "teacher":
        assigned = [a.division_id for a in TeacherClassAssignment.query.filter_by(teacher_id=uid)]
        q = q.filter(Student.division_id.in_(assigned or [-1]))
    ids = [s.id for s in q]
    sessions = GameSession.query.filter(GameSession.game_id == game.id, GameSession.student_id.in_(ids or [-1])).all()
    done = [s for s in sessions if s.status == "COMPLETED"]
    avg = {}
    if done:
        rows = (GameParameterResult.query.filter(GameParameterResult.session_id.in_([s.id for s in done]),
                                                 GameParameterResult.scoring_version == C.SCORING_VERSION,
                                                 GameParameterResult.normalized_score.isnot(None)).all())
        by = {}
        for r in rows:
            by.setdefault(r.parameter_key, []).append(r.normalized_score)
        avg = {k: {"average_score": round(sum(v) / len(v), 1), "students_with_data": len(v)} for k, v in by.items()}
    return jsonify(game_id=game_key, students_in_scope=len(ids), students_played=len({s.student_id for s in sessions}),
                   sessions_completed=len(done), parameters=avg)
