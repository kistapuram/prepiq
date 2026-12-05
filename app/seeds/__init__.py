"""Question-bank seeding. Idempotent: existing rows (matched by text/slug) are left untouched."""
import json
from pathlib import Path

from ..extensions import db
from ..models import AptitudeQuestion, CodingProblem, InterviewQuestion, TestCase
from .coding_data import JS_STARTER, PROBLEMS, PY_LINES_STARTER, PY_STARTER

_DIR = Path(__file__).parent


def _load(name: str) -> list[dict]:
    return json.loads((_DIR / name).read_text(encoding="utf-8"))


def seed_aptitude() -> int:
    existing = {text for (text,) in db.session.query(AptitudeQuestion.text)}
    added = 0
    for item in _load("aptitude.json"):
        if item["text"] in existing:
            continue
        db.session.add(AptitudeQuestion(
            category=item["category"], difficulty=item["difficulty"], text=item["text"],
            options=item["options"], correct_index=item["answer"], explanation=item["explanation"],
        ))
        added += 1
    return added


def seed_interview() -> int:
    existing = {text for (text,) in db.session.query(InterviewQuestion.text)}
    added = 0
    for item in _load("interview.json"):
        if item["text"] in existing:
            continue
        db.session.add(InterviewQuestion(**item))
        added += 1
    return added


def seed_coding() -> int:
    existing = {slug for (slug,) in db.session.query(CodingProblem.slug)}
    added = 0
    for item in PROBLEMS:
        if item["slug"] in existing:
            continue
        multiline = any("\n" in test_input for test_input, _e, _s in item["tests"])
        problem = CodingProblem(
            slug=item["slug"], title=item["title"], difficulty=item["difficulty"], topic=item["topic"],
            statement=item["statement"], input_format=item["input_format"],
            output_format=item["output_format"], constraints=item["constraints"],
            starter_code={"python": PY_LINES_STARTER if multiline else PY_STARTER, "javascript": JS_STARTER},
        )
        problem.test_cases = [TestCase(input=i, expected=e, is_sample=s) for i, e, s in item["tests"]]
        db.session.add(problem)
        added += 1
    return added


def seed_all() -> dict:
    counts = {"aptitude": seed_aptitude(), "interview": seed_interview(), "coding": seed_coding()}
    db.session.commit()
    return counts


def seed_if_empty() -> None:
    if not db.session.query(AptitudeQuestion.id).first() or not db.session.query(CodingProblem.id).first() \
            or not db.session.query(InterviewQuestion.id).first():
        seed_all()
