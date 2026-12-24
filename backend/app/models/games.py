"""Games and telemetry (tables 8-14)."""
from ..extensions import db
from .base import TimestampMixin, utcnow


class Game(db.Model):
    __tablename__ = "games"
    id = db.Column(db.Integer, primary_key=True)
    game_key = db.Column(db.String(40), unique=True, nullable=False)  # TEST_TUBE_COLOR_SORTER
    name = db.Column(db.String(80), nullable=False)
    stream = db.Column(db.String(10), nullable=False)
    description = db.Column(db.String(400))
    is_active = db.Column(db.Boolean, default=True, nullable=False)
    __table_args__ = (db.CheckConstraint("stream IN ('SCIENCE','COMMERCE','ARTS')", name="ck_game_stream"),)


class GameLevel(db.Model):
    __tablename__ = "game_levels"
    id = db.Column(db.Integer, primary_key=True)
    game_id = db.Column(db.Integer, db.ForeignKey("games.id"), nullable=False, index=True)
    level_key = db.Column(db.String(30), nullable=False)  # LEVEL-01
    difficulty = db.Column(db.String(10), nullable=False)
    config = db.Column(db.JSON, nullable=False, default=dict)
    __table_args__ = (
        db.UniqueConstraint("game_id", "level_key", name="uq_level"),
        db.CheckConstraint("difficulty IN ('EASY','MEDIUM','HARD')", name="ck_level_diff"),
    )


class GameQuestion(db.Model):
    __tablename__ = "game_questions"
    id = db.Column(db.Integer, primary_key=True)
    game_id = db.Column(db.Integer, db.ForeignKey("games.id"), nullable=False, index=True)
    question_key = db.Column(db.String(40), nullable=False)
    difficulty = db.Column(db.String(10), nullable=False)
    content = db.Column(db.JSON, nullable=False)  # tags used for deterministic evaluation
    is_active = db.Column(db.Boolean, default=True, nullable=False)
    __table_args__ = (db.UniqueConstraint("game_id", "question_key", name="uq_question"),)


class GameAssignment(db.Model, TimestampMixin):
    __tablename__ = "game_assignments"
    id = db.Column(db.Integer, primary_key=True)
    teacher_id = db.Column(db.Integer, db.ForeignKey("teachers.id"), nullable=False, index=True)
    game_id = db.Column(db.Integer, db.ForeignKey("games.id"), nullable=False)
    division_id = db.Column(db.Integer, db.ForeignKey("divisions.id"), nullable=False, index=True)
    difficulty = db.Column(db.String(10), nullable=False)
    deadline = db.Column(db.DateTime(timezone=True))


class GameSession(db.Model):
    __tablename__ = "game_sessions"
    id = db.Column(db.Integer, primary_key=True)
    session_code = db.Column(db.String(40), unique=True, nullable=False)
    student_id = db.Column(db.Integer, db.ForeignKey("students.id"), nullable=False, index=True)
    game_id = db.Column(db.Integer, db.ForeignKey("games.id"), nullable=False, index=True)
    assignment_id = db.Column(db.Integer, db.ForeignKey("game_assignments.id"))
    status = db.Column(db.String(12), default="IN_PROGRESS", nullable=False)
    started_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)
    completed_at = db.Column(db.DateTime(timezone=True))
    __table_args__ = (db.CheckConstraint("status IN ('IN_PROGRESS','COMPLETED','ABANDONED')", name="ck_session_status"),)


class GameplayEvent(db.Model):
    """Raw telemetry. Kept verbatim so parameters can be recomputed if scoring rules change."""
    __tablename__ = "gameplay_events"
    id = db.Column(db.Integer, primary_key=True)
    event_uid = db.Column(db.String(40), unique=True, nullable=False)
    student_id = db.Column(db.Integer, db.ForeignKey("students.id"), nullable=False, index=True)
    game_id = db.Column(db.Integer, db.ForeignKey("games.id"), nullable=False)
    session_id = db.Column(db.Integer, db.ForeignKey("game_sessions.id"), nullable=False, index=True)
    event_type = db.Column(db.String(40), nullable=False)
    activity_id = db.Column(db.String(40))
    selected_action = db.Column(db.String(200))
    is_correct = db.Column(db.Boolean)
    response_time = db.Column(db.Float)  # seconds
    difficulty = db.Column(db.String(10))
    client_timestamp = db.Column(db.DateTime(timezone=True), nullable=False)
    server_timestamp = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)
    event_metadata = db.Column(db.JSON, default=dict)  # game-specific fields
    __table_args__ = (db.Index("ix_events_session_time", "session_id", "client_timestamp"),)


class GameAttempt(db.Model):
    __tablename__ = "game_attempts"
    id = db.Column(db.Integer, primary_key=True)
    session_id = db.Column(db.Integer, db.ForeignKey("game_sessions.id"), nullable=False, index=True)
    activity_id = db.Column(db.String(40), nullable=False)
    attempt_no = db.Column(db.Integer, nullable=False)
    difficulty = db.Column(db.String(10))
    completed = db.Column(db.Boolean, default=False, nullable=False)
    score = db.Column(db.Float)
    started_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)
    ended_at = db.Column(db.DateTime(timezone=True))
    __table_args__ = (db.UniqueConstraint("session_id", "activity_id", "attempt_no", name="uq_attempt"),)


class GameParameterResult(db.Model):
    __tablename__ = "game_parameter_results"
    id = db.Column(db.Integer, primary_key=True)
    session_id = db.Column(db.Integer, db.ForeignKey("game_sessions.id"), nullable=False, index=True)
    parameter_key = db.Column(db.String(60), nullable=False)
    raw_value = db.Column(db.Float)
    normalized_score = db.Column(db.Float)  # 0-100; NULL means "Not enough data"
    sufficient_data = db.Column(db.Boolean, default=True, nullable=False)
    scoring_version = db.Column(db.String(20), nullable=False)
    __table_args__ = (db.UniqueConstraint("session_id", "parameter_key", "scoring_version", name="uq_param"),)
