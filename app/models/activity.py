from ..extensions import db
from .user import utcnow


class ChatMessage(db.Model):
    __tablename__ = "chat_messages"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    role = db.Column(db.String(10), nullable=False)  # user | assistant
    content = db.Column(db.Text, nullable=False)
    engine = db.Column(db.String(40), default="", nullable=False)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)

    user = db.relationship("User", back_populates="chat_messages")

    def to_dict(self):
        return {"id": self.id, "role": self.role, "content": self.content, "engine": self.engine}


class ReadinessSnapshot(db.Model):
    """History of the Readiness Engine output, used for the trend chart."""

    __tablename__ = "readiness_snapshots"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    score = db.Column(db.Float, nullable=False)
    components = db.Column(db.JSON, nullable=False)  # {key: component score}
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False, index=True)

    user = db.relationship("User", back_populates="readiness_snapshots")


class Activity(db.Model):
    """Activity feed entry written whenever a student completes something."""

    __tablename__ = "activities"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    kind = db.Column(db.String(20), nullable=False)  # aptitude | coding | resume | job_match | interview | profile
    title = db.Column(db.String(160), nullable=False)
    score = db.Column(db.Float)
    link = db.Column(db.String(200), default="", nullable=False)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False, index=True)

    user = db.relationship("User", back_populates="activities")
