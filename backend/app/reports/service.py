"""Creating, storing and re-creating report PDFs.

A report is: a database row (StudentReport) holding the data snapshot, plus a PDF file in the private report
folder. The PDF is always rendered FROM the stored snapshot, so a lost file can be rebuilt exactly.
Files are never served as static files; they are only sent by the authorised download endpoint.
"""
import os
import secrets
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from flask import current_app

from ..extensions import db
from ..models import Game, GameSession, Notification, ReportHistory, Student, StudentReport
from .data import build_report_data, integrity_hash
from .pdf import render_report

_CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"        # no 0/O/1/I to avoid mix-ups when typing a code


class ReportError(Exception):
    """A problem the person can fix (shown to them as-is)."""


def _verification_code():
    while True:
        raw = "".join(secrets.choice(_CODE_ALPHABET) for _ in range(12))
        code = f"GS-{raw[:4]}-{raw[4:8]}-{raw[8:]}"
        if not StudentReport.query.filter_by(verification_code=code).first():
            return code


def has_finished_game(student: Student) -> bool:
    return (db.session.query(GameSession.id).join(Game, Game.id == GameSession.game_id)
            .filter(GameSession.student_id == student.id, GameSession.status == "COMPLETED").first() is not None)


def report_path(report: StudentReport) -> Path:
    root = Path(current_app.config["REPORT_DIR"]).resolve()
    path = (root / report.file_path).resolve()
    if root not in path.parents:                           # never follow a stored path out of the report folder
        raise ReportError("invalid report location")
    return path


def _render_atomically(snapshot: dict, dest: Path):
    """Render to a temp file first so a failure never leaves a half-written PDF behind."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(suffix=".pdf", dir=dest.parent)
    os.close(fd)
    try:
        render_report(snapshot, tmp, current_app.config["PUBLIC_BASE_URL"])
        os.replace(tmp, dest)
    except Exception:
        if os.path.exists(tmp):
            os.remove(tmp)
        raise


def generate_report(student: Student, actor: dict, teacher_comment: str | None = None) -> StudentReport:
    """Build the snapshot from saved records, render the PDF, store both. actor: {"role", "ref"}."""
    if not has_finished_game(student):
        raise ReportError("Finish at least one game before creating a report: a report is made only from completed gameplay.")
    n = StudentReport.query.filter_by(student_id=student.id).count() + 1
    code = f"RPT-{student.student_code}-{n:03d}"
    while StudentReport.query.filter_by(report_code=code).first():
        n += 1
        code = f"RPT-{student.student_code}-{n:03d}"
    meta = {"report_code": code, "verification_code": _verification_code(),
            "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    snapshot = build_report_data(student, meta, actor, teacher_comment)

    rel = f"{student.school.code}/{code}.pdf"
    report = StudentReport(report_code=code, verification_code=meta["verification_code"], student_id=student.id,
                           file_path=rel, snapshot=snapshot, generated_by=f"{actor['role']}:{actor['ref']}")
    _render_atomically(snapshot, Path(current_app.config["REPORT_DIR"]).resolve() / rel)
    try:
        db.session.add(report)
        db.session.flush()
        db.session.add(ReportHistory(report_id=report.id, action="GENERATED", actor_role=actor["role"], actor_ref=actor["ref"]))
        if actor["role"] != "student":                    # tell the student a report was made for them
            db.session.add(Notification(recipient_role="student", recipient_id=student.id,
                                        message=f"A new report ({code}) is ready to download."))
        db.session.commit()
    except Exception:
        db.session.rollback()
        report_path(report).unlink(missing_ok=True)
        raise
    return report


def ensure_pdf(report: StudentReport) -> Path:
    """The PDF for a stored report, re-rendered from its snapshot if the file has gone missing."""
    path = report_path(report)
    if not path.exists():
        _render_atomically(report.snapshot, path)
    return path


def snapshot_is_intact(report: StudentReport) -> bool:
    snap = report.snapshot or {}
    return bool(snap.get("integrity")) and integrity_hash(snap) == snap["integrity"]


def log(report: StudentReport, action: str, actor: dict):
    db.session.add(ReportHistory(report_id=report.id, action=action, actor_role=actor["role"], actor_ref=actor["ref"]))
    db.session.commit()
