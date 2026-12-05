"""Engagement and career-tracking tables. Kept separate so existing databases need no migration."""
from ..extensions import db
from .user import utcnow

APPLICATION_STAGES = {
    "wishlist": "Wishlist", "applied": "Applied", "assessment": "Assessment",
    "interview": "Interview", "offer": "Offer", "rejected": "Rejected",
}


def _owned_by_user(name: str, **options):
    """Relationship to User that deletes these rows together with their owner."""
    return db.relationship("User", backref=db.backref(name, cascade="all, delete-orphan", **options))


class UserSettings(db.Model):
    __tablename__ = "user_settings"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, unique=True)
    public_slug = db.Column(db.String(24), unique=True, index=True)
    is_public = db.Column(db.Boolean, default=False, nullable=False)
    on_leaderboard = db.Column(db.Boolean, default=False, nullable=False)
    is_officer = db.Column(db.Boolean, default=False, nullable=False)
    is_demo = db.Column(db.Boolean, default=False, nullable=False)

    user = _owned_by_user("settings_row", uselist=False)


class JobApplication(db.Model):
    __tablename__ = "job_applications"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    company = db.Column(db.String(100), nullable=False)
    role = db.Column(db.String(100), nullable=False)
    stage = db.Column(db.String(12), default="wishlist", nullable=False)
    link = db.Column(db.String(300), default="", nullable=False)
    notes = db.Column(db.String(600), default="", nullable=False)
    deadline = db.Column(db.Date)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)
    updated_at = db.Column(db.DateTime, default=utcnow, onupdate=utcnow, nullable=False)

    user = _owned_by_user("applications", lazy="dynamic")


class CareerDocument(db.Model):
    """Output of the Career Studio: a cover letter, rewritten bullets or a study roadmap."""

    __tablename__ = "career_documents"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    kind = db.Column(db.String(16), nullable=False)  # cover_letter | bullets | roadmap
    title = db.Column(db.String(160), nullable=False)
    content = db.Column(db.Text, nullable=False)
    engine = db.Column(db.String(40), nullable=False)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)

    user = _owned_by_user("career_documents", lazy="dynamic")
