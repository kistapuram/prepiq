from ..extensions import db
from .user import utcnow


class InterviewQuestion(db.Model):
    __tablename__ = "interview_questions"

    id = db.Column(db.Integer, primary_key=True)
    category = db.Column(db.String(20), nullable=False, index=True)  # hr | behavioral | technical
    topic = db.Column(db.String(40), default="", nullable=False)
    text = db.Column(db.Text, nullable=False, unique=True)
    keywords = db.Column(db.JSON, nullable=False)  # concepts a relevant answer touches
    guidance = db.Column(db.Text, default="", nullable=False)  # what a strong answer covers


class InterviewSession(db.Model):
    __tablename__ = "interview_sessions"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    category = db.Column(db.String(20), nullable=False)
    role = db.Column(db.String(80), default="", nullable=False)
    status = db.Column(db.String(12), default="in_progress", nullable=False)  # in_progress | completed
    overall_score = db.Column(db.Float)  # 0-100
    summary = db.Column(db.Text, default="", nullable=False)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)
    completed_at = db.Column(db.DateTime)

    user = db.relationship("User", back_populates="interview_sessions")
    answers = db.relationship(
        "InterviewAnswer", back_populates="session", cascade="all, delete-orphan", order_by="InterviewAnswer.position"
    )

    @property
    def answered_count(self) -> int:
        return sum(1 for a in self.answers if a.answer is not None)

    @property
    def next_answer(self):
        return next((a for a in self.answers if a.answer is None), None)


class InterviewAnswer(db.Model):
    __tablename__ = "interview_answers"

    id = db.Column(db.Integer, primary_key=True)
    session_id = db.Column(
        db.Integer, db.ForeignKey("interview_sessions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    question_id = db.Column(db.Integer, db.ForeignKey("interview_questions.id"), nullable=False)
    position = db.Column(db.Integer, nullable=False)
    answer = db.Column(db.Text)  # NULL until answered
    clarity = db.Column(db.Float)
    relevance = db.Column(db.Float)
    specificity = db.Column(db.Float)
    score = db.Column(db.Float)  # 0-100
    feedback = db.Column(db.Text, default="", nullable=False)
    tips = db.Column(db.JSON)
    engine = db.Column(db.String(40), default="", nullable=False)

    session = db.relationship("InterviewSession", back_populates="answers")
    question = db.relationship("InterviewQuestion")

    def to_dict(self):
        return {
            "position": self.position, "clarity": self.clarity, "relevance": self.relevance,
            "specificity": self.specificity, "score": self.score, "feedback": self.feedback,
            "tips": self.tips or [], "engine": self.engine,
        }
