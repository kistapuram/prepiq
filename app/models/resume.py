from ..extensions import db
from .user import utcnow


class Resume(db.Model):
    __tablename__ = "resumes"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    filename = db.Column(db.String(200), nullable=False)  # original name, display only
    stored_name = db.Column(db.String(80), nullable=False, unique=True)  # random name on disk
    text = db.Column(db.Text, nullable=False)
    score = db.Column(db.Integer, nullable=False)  # 0-100
    breakdown = db.Column(db.JSON, nullable=False)  # [{label, score, max}]
    skills = db.Column(db.JSON, nullable=False)
    strengths = db.Column(db.JSON, nullable=False)
    weaknesses = db.Column(db.JSON, nullable=False)
    suggestions = db.Column(db.JSON, nullable=False)
    engine = db.Column(db.String(40), nullable=False)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)

    user = db.relationship("User", back_populates="resumes")

    __table_args__ = (db.CheckConstraint("score >= 0 AND score <= 100", name="ck_resumes_score_range"),)


class JobMatch(db.Model):
    __tablename__ = "job_matches"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    resume_id = db.Column(db.Integer, db.ForeignKey("resumes.id", ondelete="SET NULL"))
    job_title = db.Column(db.String(120), default="", nullable=False)
    job_description = db.Column(db.Text, nullable=False)
    match_percent = db.Column(db.Integer, nullable=False)
    matching_skills = db.Column(db.JSON, nullable=False)
    missing_skills = db.Column(db.JSON, nullable=False)
    recommendations = db.Column(db.JSON, nullable=False)  # [{skill, advice}]
    engine = db.Column(db.String(40), nullable=False)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)

    user = db.relationship("User", back_populates="job_matches")
    resume = db.relationship("Resume")

    __table_args__ = (
        db.CheckConstraint("match_percent >= 0 AND match_percent <= 100", name="ck_job_matches_percent_range"),
    )
