from datetime import datetime, timezone

from flask_login import UserMixin
from werkzeug.security import check_password_hash, generate_password_hash

from ..extensions import db, login_manager


def utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


class User(UserMixin, db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), nullable=False)
    email = db.Column(db.String(120), nullable=False, unique=True, index=True)
    password_hash = db.Column(db.String(255), nullable=False)

    college = db.Column(db.String(120), default="", nullable=False)
    branch = db.Column(db.String(80), default="", nullable=False)
    graduation_year = db.Column(db.Integer)
    cgpa = db.Column(db.Float)
    target_role = db.Column(db.String(80), default="", nullable=False)
    skills = db.Column(db.Text, default="", nullable=False)  # comma separated
    linkedin = db.Column(db.String(200), default="", nullable=False)
    github = db.Column(db.String(200), default="", nullable=False)
    bio = db.Column(db.String(400), default="", nullable=False)

    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)
    updated_at = db.Column(db.DateTime, default=utcnow, onupdate=utcnow, nullable=False)

    __table_args__ = (
        db.CheckConstraint("cgpa IS NULL OR (cgpa >= 0 AND cgpa <= 10)", name="ck_users_cgpa_range"),
    )

    _owned = dict(back_populates="user", cascade="all, delete-orphan", lazy="dynamic")
    projects = db.relationship("Project", order_by="Project.created_at.desc()", **_owned)
    certifications = db.relationship("Certification", order_by="Certification.created_at.desc()", **_owned)
    aptitude_attempts = db.relationship("AptitudeAttempt", **_owned)
    submissions = db.relationship("Submission", **_owned)
    resumes = db.relationship("Resume", **_owned)
    job_matches = db.relationship("JobMatch", **_owned)
    interview_sessions = db.relationship("InterviewSession", **_owned)
    chat_messages = db.relationship("ChatMessage", **_owned)
    readiness_snapshots = db.relationship("ReadinessSnapshot", **_owned)
    activities = db.relationship("Activity", **_owned)

    def set_password(self, password: str) -> None:
        self.password_hash = generate_password_hash(password)

    def check_password(self, password: str) -> bool:
        return check_password_hash(self.password_hash, password)

    @property
    def first_name(self) -> str:
        return self.name.split()[0] if self.name.strip() else "there"

    @property
    def initials(self) -> str:
        parts = self.name.split()
        return "".join(p[0] for p in parts[:2]).upper() or "?"

    @property
    def skill_list(self) -> list[str]:
        return [s.strip() for s in (self.skills or "").split(",") if s.strip()]

    @property
    def profile_completion(self) -> int:
        checks = [
            self.college, self.branch, self.graduation_year, self.cgpa is not None,
            self.target_role, self.skills, self.linkedin or self.github,
            self.projects.count() > 0,
        ]
        return round(100 * sum(bool(c) for c in checks) / len(checks))


class Project(db.Model):
    __tablename__ = "projects"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    title = db.Column(db.String(120), nullable=False)
    description = db.Column(db.String(600), default="", nullable=False)
    tech_stack = db.Column(db.String(200), default="", nullable=False)
    link = db.Column(db.String(200), default="", nullable=False)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)

    user = db.relationship("User", back_populates="projects")

    def to_dict(self):
        return {
            "id": self.id, "title": self.title, "description": self.description,
            "tech_stack": self.tech_stack, "link": self.link,
        }


class Certification(db.Model):
    __tablename__ = "certifications"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    name = db.Column(db.String(120), nullable=False)
    issuer = db.Column(db.String(120), default="", nullable=False)
    year = db.Column(db.Integer)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)

    user = db.relationship("User", back_populates="certifications")

    def to_dict(self):
        return {"id": self.id, "name": self.name, "issuer": self.issuer, "year": self.year}


@login_manager.user_loader
def load_user(user_id: str):
    return db.session.get(User, int(user_id)) if user_id.isdigit() else None
