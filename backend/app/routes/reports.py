"""Report endpoints: generate, view, download, list, and public verification.

Access: a student sees only their own reports; a teacher only reports of students in their assigned classes;
an admin any. Everyone else gets "not found" (so report codes cannot be probed). The public verify endpoint
needs no login and returns NO student information.
"""
from flask import Blueprint, jsonify, request, send_file
from flask_jwt_extended import get_jwt, get_jwt_identity

from ..authentication.guards import roles_required
from ..extensions import db, limiter
from ..models import Student, StudentReport, TeacherClassAssignment
from ..reports import service
from ..reports.content import GAME_INFO
from .analytics import _visible_student

bp = Blueprint("reports", __name__, url_prefix="/api")

MAX_COMMENT = 1000


def _actor():
    claims = get_jwt()
    return {"role": claims["role"], "ref": claims["code"]}


def _visible_report(code):
    """The report if the caller may see it, else None (callers answer 404)."""
    report = StudentReport.query.filter_by(report_code=code).first()
    if not report:
        return None
    student = db.session.get(Student, report.student_id)
    return report if _visible_student(student.student_code) else None


def _meta(report, with_codes=True):
    snap = report.snapshot or {}
    ov = snap.get("overview", {})
    out = {"report_id": report.report_code, "generated_at": report.generated_at.isoformat(), "generated_by": report.generated_by.split(":")[0],
           "student_id": snap.get("student", {}).get("student_id"), "student_name": snap.get("student", {}).get("name"),
           "games": [g["name"] for g in snap.get("games", [])], "games_completed": ov.get("games_completed", 0),
           "skills_measured": sum(1 for s in snap.get("skills", []) if s["score"] is not None),
           "top_careers": [c["profession"] for c in snap.get("careers", [])[:3]],
           "has_teacher_comment": bool(snap.get("teacher_comment")),
           "download_url": f"/api/reports/{report.report_code}/download"}
    if with_codes:
        out["verification_code"] = report.verification_code
    return out


@bp.post("/reports/generate/<student_code>")
@roles_required("student", "teacher", "admin")
@limiter.limit("20 per hour")
def generate(student_code):
    student = _visible_student(student_code)
    if not student:
        return jsonify(error="not found"), 404
    body = request.get_json(silent=True) or {}
    comment = body.get("teacher_comment")
    actor = _actor()
    if comment is not None:
        if actor["role"] == "student":
            return jsonify(error="only a teacher can add a teacher comment"), 403
        if not isinstance(comment, str) or len(comment.strip()) > MAX_COMMENT:
            return jsonify(error="validation", errors={"teacher_comment": f"text of up to {MAX_COMMENT} characters"}), 400
        comment = comment.strip() or None
    try:
        report = service.generate_report(student, actor, comment)
    except service.ReportError as e:
        return jsonify(error=str(e)), 409
    return jsonify(_meta(report)), 201


@bp.get("/reports/verify/<verification_code>")
@limiter.limit("30 per minute")
def verify(verification_code):
    """Public. Confirms a printed report is genuine. Deliberately reveals nothing about the student."""
    report = StudentReport.query.filter_by(verification_code=verification_code.strip().upper()).first()
    if not report:
        return jsonify(valid=False), 404
    snap = report.snapshot or {}
    intact = service.snapshot_is_intact(report)
    return jsonify(valid=intact, issuer="GameSense", issued_on=report.generated_at.date().isoformat(),
                   data_fingerprint=(snap.get("integrity") or "")[:24],
                   message=("This report was issued by GameSense from saved gameplay records." if intact
                            else "The stored data for this report does not match its fingerprint. Do not rely on it."))


@bp.get("/reports/<report_code>")
@roles_required("student", "teacher", "admin")
def view(report_code):
    report = _visible_report(report_code)
    if not report:
        return jsonify(error="not found"), 404
    service.log(report, "VIEWED", _actor())
    return jsonify(_meta(report))


@bp.get("/reports/<report_code>/download")
@roles_required("student", "teacher", "admin")
def download(report_code):
    report = _visible_report(report_code)
    if not report:
        return jsonify(error="not found"), 404
    path = service.ensure_pdf(report)
    service.log(report, "DOWNLOADED", _actor())
    resp = send_file(path, mimetype="application/pdf", as_attachment=True, download_name=f"GameSense-Report-{report.report_code}.pdf")
    resp.headers["Cache-Control"] = "no-store"          # a student's report must not linger in shared caches
    return resp


@bp.get("/students/reports")
@roles_required("student")
def my_reports():
    rows = StudentReport.query.filter_by(student_id=int(get_jwt_identity())).order_by(StudentReport.id.desc()).all()
    return jsonify([_meta(r) for r in rows])


@bp.get("/teachers/reports")
@roles_required("teacher")
def teacher_reports():
    """Reports of the teacher's own students; optional ?student_id=DYP-STU-0001 narrows it to one student."""
    wanted = request.args.get("student_id")
    if wanted:
        student = _visible_student(wanted)
        if not student:
            return jsonify(error="not found"), 404
        ids = [student.id]
    else:
        assigned = [a.division_id for a in TeacherClassAssignment.query.filter_by(teacher_id=int(get_jwt_identity()))]
        ids = [s.id for s in Student.query.filter(Student.division_id.in_(assigned or [-1]))]
    rows = StudentReport.query.filter(StudentReport.student_id.in_(ids or [-1])).order_by(StudentReport.id.desc()).limit(200).all()
    return jsonify([_meta(r) for r in rows])
