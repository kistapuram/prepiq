from ..extensions import db
from .user import utcnow


class AptitudeQuestion(db.Model):
    __tablename__ = "aptitude_questions"

    id = db.Column(db.Integer, primary_key=True)
    category = db.Column(db.String(30), nullable=False, index=True)  # quantitative | logical | verbal
    difficulty = db.Column(db.String(10), nullable=False, default="medium")
    text = db.Column(db.Text, nullable=False, unique=True)
    options = db.Column(db.JSON, nullable=False)
    correct_index = db.Column(db.Integer, nullable=False)
    explanation = db.Column(db.Text, default="", nullable=False)


class AptitudeAttempt(db.Model):
    __tablename__ = "aptitude_attempts"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    category = db.Column(db.String(30), nullable=False)  # a category or "mixed"
    total = db.Column(db.Integer, nullable=False)
    correct = db.Column(db.Integer, default=0, nullable=False)
    score = db.Column(db.Float, default=0, nullable=False)  # 0-100
    time_limit = db.Column(db.Integer, nullable=False)  # seconds
    duration = db.Column(db.Integer)  # seconds actually used
    status = db.Column(db.String(12), default="in_progress", nullable=False)  # in_progress | completed
    started_at = db.Column(db.DateTime, default=utcnow, nullable=False)
    completed_at = db.Column(db.DateTime)

    user = db.relationship("User", back_populates="aptitude_attempts")
    answers = db.relationship(
        "AptitudeAnswer", back_populates="attempt", cascade="all, delete-orphan", order_by="AptitudeAnswer.position"
    )

    __table_args__ = (db.Index("ix_aptitude_attempts_user_status", "user_id", "status"),)


class AptitudeAnswer(db.Model):
    __tablename__ = "aptitude_answers"

    id = db.Column(db.Integer, primary_key=True)
    attempt_id = db.Column(
        db.Integer, db.ForeignKey("aptitude_attempts.id", ondelete="CASCADE"), nullable=False, index=True
    )
    question_id = db.Column(db.Integer, db.ForeignKey("aptitude_questions.id"), nullable=False)
    position = db.Column(db.Integer, nullable=False)
    selected_index = db.Column(db.Integer)
    is_correct = db.Column(db.Boolean, default=False, nullable=False)

    attempt = db.relationship("AptitudeAttempt", back_populates="answers")
    question = db.relationship("AptitudeQuestion")

    __table_args__ = (db.UniqueConstraint("attempt_id", "question_id", name="uq_attempt_question"),)
