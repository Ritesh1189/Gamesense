"""Schools, users and class structure (tables 1-7)."""
from ..extensions import db
from .base import TimestampMixin, utcnow

BOARDS = ("CBSE", "State Board", "ICSE", "Other")


class School(db.Model, TimestampMixin):
    __tablename__ = "schools"
    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(10), unique=True, nullable=False, index=True)  # e.g. DYP
    name = db.Column(db.String(200), nullable=False)
    district = db.Column(db.String(100))
    taluka = db.Column(db.String(100))
    city = db.Column(db.String(100))
    state = db.Column(db.String(100))
    board = db.Column(db.String(20), nullable=False)
    is_active = db.Column(db.Boolean, default=True, nullable=False)
    # Per-school counters give permanent, gap-free IDs (see services/ids.py).
    student_seq = db.Column(db.Integer, default=0, nullable=False)
    teacher_seq = db.Column(db.Integer, default=0, nullable=False)
    __table_args__ = (db.CheckConstraint(f"board IN {BOARDS}", name="ck_school_board"),)


class AdminUser(db.Model, TimestampMixin):
    __tablename__ = "admin_users"
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(60), unique=True, nullable=False)
    email = db.Column(db.String(200), unique=True, nullable=False)
    password_hash = db.Column(db.String(128), nullable=False)
    is_active = db.Column(db.Boolean, default=True, nullable=False)


class Teacher(db.Model, TimestampMixin):
    __tablename__ = "teachers"
    id = db.Column(db.Integer, primary_key=True)
    teacher_code = db.Column(db.String(30), unique=True, nullable=False, index=True)  # DYP-TEA-001
    school_id = db.Column(db.Integer, db.ForeignKey("schools.id"), nullable=False, index=True)
    name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(200), nullable=False)
    password_hash = db.Column(db.String(128), nullable=False)
    is_active = db.Column(db.Boolean, default=True, nullable=False)
    school = db.relationship("School", backref="teachers")


class SchoolClass(db.Model, TimestampMixin):
    __tablename__ = "classes"
    id = db.Column(db.Integer, primary_key=True)
    school_id = db.Column(db.Integer, db.ForeignKey("schools.id"), nullable=False, index=True)
    grade = db.Column(db.Integer, nullable=False)
    academic_year = db.Column(db.String(9), nullable=False)  # e.g. 2026-2027
    __table_args__ = (
        db.UniqueConstraint("school_id", "grade", "academic_year", name="uq_class"),
        db.CheckConstraint("grade BETWEEN 8 AND 10", name="ck_class_grade"),
    )
    school = db.relationship("School", backref="classes")


class Division(db.Model, TimestampMixin):
    __tablename__ = "divisions"
    id = db.Column(db.Integer, primary_key=True)
    class_id = db.Column(db.Integer, db.ForeignKey("classes.id"), nullable=False, index=True)
    name = db.Column(db.String(5), nullable=False)
    invite_code = db.Column(db.String(16), unique=True, nullable=False)  # school-issued class invitation
    __table_args__ = (db.UniqueConstraint("class_id", "name", name="uq_division"),)
    school_class = db.relationship("SchoolClass", backref="divisions")


class TeacherClassAssignment(db.Model):
    __tablename__ = "teacher_class_assignments"
    id = db.Column(db.Integer, primary_key=True)
    teacher_id = db.Column(db.Integer, db.ForeignKey("teachers.id"), nullable=False, index=True)
    division_id = db.Column(db.Integer, db.ForeignKey("divisions.id"), nullable=False, index=True)
    assigned_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)
    __table_args__ = (db.UniqueConstraint("teacher_id", "division_id", name="uq_teacher_division"),)
    teacher = db.relationship("Teacher", backref="assignments")
    division = db.relationship("Division", backref="teacher_assignments")


class Student(db.Model, TimestampMixin):
    __tablename__ = "students"
    id = db.Column(db.Integer, primary_key=True)
    # Permanent ID: never derived from name/class/division (they change).
    student_code = db.Column(db.String(30), unique=True, nullable=False, index=True)
    school_id = db.Column(db.Integer, db.ForeignKey("schools.id"), nullable=False, index=True)
    division_id = db.Column(db.Integer, db.ForeignKey("divisions.id"), nullable=False, index=True)
    full_name = db.Column(db.String(120), nullable=False)
    roll_number = db.Column(db.Integer, nullable=False)
    password_hash = db.Column(db.String(128), nullable=False)
    education_board = db.Column(db.String(20), nullable=False)
    date_of_birth = db.Column(db.Date)  # optional
    guardian_contact = db.Column(db.String(200))  # optional, only with consent
    consent_given = db.Column(db.Boolean, default=False, nullable=False)
    consent_at = db.Column(db.DateTime(timezone=True))
    is_active = db.Column(db.Boolean, default=True, nullable=False)
    __table_args__ = (db.UniqueConstraint("division_id", "roll_number", name="uq_roll_in_division"),)
    school = db.relationship("School", backref="students")
    division = db.relationship("Division", backref="students")
