"""Skills, professions, reports and admin tables (tables 16-25) plus the JWT blocklist."""
from ..extensions import db
from .base import utcnow


class SkillCategory(db.Model):
    __tablename__ = "skill_categories"
    id = db.Column(db.Integer, primary_key=True)
    skill_key = db.Column(db.String(40), unique=True, nullable=False)
    name = db.Column(db.String(80), nullable=False)
    stream = db.Column(db.String(10))
    # {"parameter_key": weight}; admin-editable so weights change without code changes.
    parameter_weights = db.Column(db.JSON, nullable=False, default=dict)


class SkillScore(db.Model):
    __tablename__ = "skill_scores"
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey("students.id"), nullable=False, index=True)
    skill_id = db.Column(db.Integer, db.ForeignKey("skill_categories.id"), nullable=False)
    score = db.Column(db.Float)  # NULL => "Not enough data"
    evidence_count = db.Column(db.Integer, default=0, nullable=False)
    scoring_version = db.Column(db.String(20), nullable=False)
    computed_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)
    __table_args__ = (db.UniqueConstraint("student_id", "skill_id", "scoring_version", name="uq_skill_score"),)


class Profession(db.Model):
    __tablename__ = "professions"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), unique=True, nullable=False)
    field = db.Column(db.String(60))
    description = db.Column(db.String(400))


class ProfessionSkillWeight(db.Model):
    __tablename__ = "profession_skill_weights"
    id = db.Column(db.Integer, primary_key=True)
    profession_id = db.Column(db.Integer, db.ForeignKey("professions.id"), nullable=False, index=True)
    skill_id = db.Column(db.Integer, db.ForeignKey("skill_categories.id"), nullable=False)
    weight = db.Column(db.Float, nullable=False)
    __table_args__ = (
        db.UniqueConstraint("profession_id", "skill_id", name="uq_prof_skill"),
        db.CheckConstraint("weight > 0", name="ck_weight_pos"),
    )
    profession = db.relationship("Profession", backref="skill_weights")


class CareerRecommendation(db.Model):
    __tablename__ = "career_recommendations"
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey("students.id"), nullable=False, index=True)
    profession_id = db.Column(db.Integer, db.ForeignKey("professions.id"), nullable=False)
    match_score = db.Column(db.Float, nullable=False)
    explanation = db.Column(db.JSON, nullable=False)  # contributing skills, strengths, explore-next
    scoring_version = db.Column(db.String(20), nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)


class StudentInterest(db.Model):
    __tablename__ = "student_interests"
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey("students.id"), nullable=False, index=True)
    interest = db.Column(db.String(80), nullable=False)
    source = db.Column(db.String(20), default="SELF", nullable=False)  # SELF or STREAM_EXPLORED
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)
    __table_args__ = (db.UniqueConstraint("student_id", "interest", name="uq_interest"),)


class StudentReport(db.Model):
    __tablename__ = "student_reports"
    id = db.Column(db.Integer, primary_key=True)
    report_code = db.Column(db.String(40), unique=True, nullable=False)
    verification_code = db.Column(db.String(40), unique=True, nullable=False)
    student_id = db.Column(db.Integer, db.ForeignKey("students.id"), nullable=False, index=True)
    file_path = db.Column(db.String(300))  # private storage, never a public URL
    snapshot = db.Column(db.JSON)  # exact data the PDF was generated from
    generated_by = db.Column(db.String(40))
    generated_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)


class ReportHistory(db.Model):
    __tablename__ = "report_history"
    id = db.Column(db.Integer, primary_key=True)
    report_id = db.Column(db.Integer, db.ForeignKey("student_reports.id"), nullable=False, index=True)
    action = db.Column(db.String(20), nullable=False)  # GENERATED / DOWNLOADED / VIEWED
    actor_role = db.Column(db.String(10), nullable=False)
    actor_ref = db.Column(db.String(40), nullable=False)
    at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)


class Notification(db.Model):
    __tablename__ = "notifications"
    id = db.Column(db.Integer, primary_key=True)
    recipient_role = db.Column(db.String(10), nullable=False)
    recipient_id = db.Column(db.Integer, nullable=False, index=True)
    message = db.Column(db.String(300), nullable=False)
    is_read = db.Column(db.Boolean, default=False, nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)


class AuditLog(db.Model):
    __tablename__ = "audit_logs"
    id = db.Column(db.Integer, primary_key=True)
    actor_role = db.Column(db.String(10), nullable=False)
    actor_ref = db.Column(db.String(40), nullable=False)
    action = db.Column(db.String(60), nullable=False, index=True)
    target = db.Column(db.String(80))
    details = db.Column(db.JSON)
    at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)


class TokenBlocklist(db.Model):
    """Revoked JWTs (logout)."""
    __tablename__ = "token_blocklist"
    id = db.Column(db.Integer, primary_key=True)
    jti = db.Column(db.String(64), unique=True, nullable=False, index=True)
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)
