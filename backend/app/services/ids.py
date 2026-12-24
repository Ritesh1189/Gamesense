"""Permanent identifier generation.

Student ID: <SCHOOL>-STU-0001, Teacher ID: <SCHOOL>-TEA-001.
IDs are sequence-based on purpose: name, class and division change over time, so none of
them may appear in an ID. The per-school counter row is locked while incrementing so two
concurrent registrations can never receive the same number (on PostgreSQL, FOR UPDATE).
"""
import re
import secrets

from ..extensions import db
from ..models import School


def _locked_school(school_id: int) -> School:
    return db.session.query(School).filter_by(id=school_id).with_for_update().one()


def next_student_code(school_id: int) -> str:
    school = _locked_school(school_id)
    school.student_seq += 1
    return f"{school.code}-STU-{school.student_seq:04d}"


def next_teacher_code(school_id: int) -> str:
    school = _locked_school(school_id)
    school.teacher_seq += 1
    return f"{school.code}-TEA-{school.teacher_seq:03d}"


def generate_school_code(name: str) -> str:
    """Initials of the school name (max 4 letters), made unique by a numeric suffix."""
    words = re.findall(r"[A-Za-z]+", name)
    base = "".join(w[0] for w in words if w.lower() not in {"of", "the", "and"}).upper()[:4] or "SCH"
    code, n = base, 1
    while School.query.filter_by(code=code).first():
        n += 1
        code = f"{base}{n}"
    return code


def generate_invite_code() -> str:
    return secrets.token_urlsafe(9).replace("-", "A").replace("_", "B")[:12].upper()
