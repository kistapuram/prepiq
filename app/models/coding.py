from ..extensions import db
from .user import utcnow

DIFFICULTY_POINTS = {"easy": 1, "medium": 2, "hard": 3}


class CodingProblem(db.Model):
    __tablename__ = "coding_problems"

    id = db.Column(db.Integer, primary_key=True)
    slug = db.Column(db.String(80), nullable=False, unique=True, index=True)
    title = db.Column(db.String(120), nullable=False)
    difficulty = db.Column(db.String(10), nullable=False, index=True)
    topic = db.Column(db.String(40), nullable=False, index=True)
    statement = db.Column(db.Text, nullable=False)
    input_format = db.Column(db.Text, default="", nullable=False)
    output_format = db.Column(db.Text, default="", nullable=False)
    constraints = db.Column(db.Text, default="", nullable=False)
    starter_code = db.Column(db.JSON, nullable=False)  # {"python": "...", "javascript": "..."}

    test_cases = db.relationship(
        "TestCase", back_populates="problem", cascade="all, delete-orphan", order_by="TestCase.id"
    )

    @property
    def points(self) -> int:
        return DIFFICULTY_POINTS.get(self.difficulty, 1)

    @property
    def samples(self):
        return [t for t in self.test_cases if t.is_sample]


class TestCase(db.Model):
    __tablename__ = "test_cases"
    __test__ = False  # not a pytest class

    id = db.Column(db.Integer, primary_key=True)
    problem_id = db.Column(
        db.Integer, db.ForeignKey("coding_problems.id", ondelete="CASCADE"), nullable=False, index=True
    )
    input = db.Column(db.Text, nullable=False)
    expected = db.Column(db.Text, nullable=False)
    is_sample = db.Column(db.Boolean, default=False, nullable=False)

    problem = db.relationship("CodingProblem", back_populates="test_cases")


class Submission(db.Model):
    __tablename__ = "submissions"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    problem_id = db.Column(db.Integer, db.ForeignKey("coding_problems.id"), nullable=False, index=True)
    language = db.Column(db.String(20), nullable=False)
    code = db.Column(db.Text, nullable=False)
    status = db.Column(db.String(20), nullable=False)  # accepted | wrong_answer | runtime_error | timeout
    passed = db.Column(db.Integer, default=0, nullable=False)
    total = db.Column(db.Integer, default=0, nullable=False)
    runtime_ms = db.Column(db.Integer, default=0, nullable=False)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)

    user = db.relationship("User", back_populates="submissions")
    problem = db.relationship("CodingProblem")

    def to_dict(self):
        return {
            "id": self.id, "language": self.language, "status": self.status, "passed": self.passed,
            "total": self.total, "runtime_ms": self.runtime_ms,
            "created_at": self.created_at.strftime("%d %b %Y, %H:%M"),
        }
