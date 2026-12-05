"""Readiness Engine: consolidates every module into one 0-100 Placement Readiness Score.

score = sum(component_score * weight) / 100, where each component is normalised to 0-100
and the weights come from config.READINESS_WEIGHTS. A module the student has not attempted
contributes 0, so the score reflects demonstrated readiness rather than potential.
"""
from datetime import timedelta

from flask import current_app
from sqlalchemy import func

from ..extensions import db
from ..models import (
    Activity, AptitudeAttempt, CodingProblem, InterviewSession, JobMatch, ReadinessSnapshot, Resume, Submission,
)
from ..models.coding import DIFFICULTY_POINTS
from ..models.user import utcnow

RECENT_APTITUDE_ATTEMPTS = 5
RECENT_INTERVIEWS = 3
RECENT_JOB_MATCHES = 3
TARGET_PROJECTS = 3
TARGET_CERTIFICATIONS = 2

LEVELS = [
    (85, "Placement ready", "You are performing at a level that clears most campus drives."),
    (70, "Nearly ready", "A focused push on your weakest module will get you there."),
    (50, "Developing", "The foundations are in place; build consistency across modules."),
    (25, "Getting started", "Keep going: complete each module once to establish a baseline."),
    (0, "Not yet assessed", "Complete a few modules so the engine has evidence to score."),
]

META = {
    "aptitude": ("Aptitude", "aptitude.index", "Take an aptitude test"),
    "coding": ("Coding", "coding.index", "Solve a coding problem"),
    "resume": ("Resume", "resume.index", "Upload your resume"),
    "interview": ("Mock interview", "interview.index", "Start a mock interview"),
    "job_match": ("Job match", "jobmatch.index", "Match your resume to a job"),
    "cgpa": ("CGPA", "profile.index", "Add your CGPA"),
    "projects": ("Projects", "profile.index", "Add your projects"),
    "certifications": ("Certifications", "profile.index", "Add a certification"),
}


def _average(values: list[float]) -> float | None:
    return sum(values) / len(values) if values else None


def _aptitude(user):
    rows = (user.aptitude_attempts.filter_by(status="completed")
            .order_by(AptitudeAttempt.completed_at.desc()).limit(RECENT_APTITUDE_ATTEMPTS).all())
    score = _average([r.score for r in rows])
    return score, (f"Average of your last {len(rows)} test(s)" if rows else "No tests taken yet")


def _coding(user):
    total_points = sum(DIFFICULTY_POINTS.get(d, 1) * n for d, n in
                       db.session.query(CodingProblem.difficulty, func.count()).group_by(CodingProblem.difficulty))
    solved = (db.session.query(CodingProblem.id, CodingProblem.difficulty)
              .join(Submission, Submission.problem_id == CodingProblem.id)
              .filter(Submission.user_id == user.id, Submission.status == "accepted").distinct().all())
    if not solved:
        attempted = user.submissions.count() > 0
        return (0.0 if attempted else None), ("No accepted solutions yet" if attempted else "No problems attempted yet")
    earned = sum(DIFFICULTY_POINTS.get(d, 1) for _id, d in solved)
    return 100 * earned / max(1, total_points), f"{len(solved)} problem(s) solved, weighted by difficulty"


def _resume(user):
    latest = user.resumes.order_by(Resume.created_at.desc()).first()
    return (float(latest.score), "Score of your latest resume") if latest else (None, "No resume uploaded yet")


def _interview(user):
    rows = (user.interview_sessions.filter_by(status="completed")
            .order_by(InterviewSession.completed_at.desc()).limit(RECENT_INTERVIEWS).all())
    score = _average([r.overall_score or 0 for r in rows])
    return score, (f"Average of your last {len(rows)} interview(s)" if rows else "No interviews completed yet")


def _job_match(user):
    rows = user.job_matches.order_by(JobMatch.created_at.desc()).limit(RECENT_JOB_MATCHES).all()
    score = _average([float(r.match_percent) for r in rows])
    return score, (f"Average of your last {len(rows)} job match(es)" if rows else "No job matches run yet")


def _cgpa(user):
    if user.cgpa is None:
        return None, "CGPA not added to your profile"
    return user.cgpa * 10, f"{user.cgpa:g} on a 10-point scale"


def _projects(user):
    count = user.projects.count()
    if not count:
        return None, "No projects added yet"
    return 100 * min(count, TARGET_PROJECTS) / TARGET_PROJECTS, f"{count} of {TARGET_PROJECTS} target projects"


def _certifications(user):
    count = user.certifications.count()
    if not count:
        return None, "No certifications added yet"
    return (100 * min(count, TARGET_CERTIFICATIONS) / TARGET_CERTIFICATIONS,
            f"{count} of {TARGET_CERTIFICATIONS} target certifications")


_SOURCES = {
    "aptitude": _aptitude, "coding": _coding, "resume": _resume, "interview": _interview,
    "job_match": _job_match, "cgpa": _cgpa, "projects": _projects, "certifications": _certifications,
}


def compute(user) -> dict:
    weights = current_app.config["READINESS_WEIGHTS"]
    components = []
    for key, weight in weights.items():
        raw, basis = _SOURCES[key](user)
        score = round(max(0.0, min(100.0, raw)), 1) if raw is not None else 0.0
        label, endpoint, action = META[key]
        components.append({
            "key": key, "label": label, "weight": weight, "score": score, "assessed": raw is not None,
            "contribution": round(score * weight / 100, 1), "max_gain": round((100 - score) * weight / 100, 1),
            "basis": basis, "endpoint": endpoint, "action": action,
        })

    total = round(sum(c["score"] * c["weight"] for c in components) / sum(weights.values()), 1)
    level, description = next((name, text) for floor, name, text in LEVELS if total >= floor)
    if not any(c["assessed"] for c in components):
        level, description = LEVELS[-1][1], LEVELS[-1][2]

    # The best next step is the component with the most score still to gain.
    focus = sorted(components, key=lambda c: c["max_gain"], reverse=True)
    return {
        "score": total, "level": level, "description": description, "components": components,
        "focus": [c for c in focus if c["max_gain"] > 0][:3],
        "assessed_count": sum(c["assessed"] for c in components),
    }


def record(user, commit: bool = True) -> dict:
    """Recompute and store a snapshot when the score changed (or once a day)."""
    result = compute(user)
    last = user.readiness_snapshots.order_by(ReadinessSnapshot.created_at.desc()).first()
    stale = last is None or utcnow() - last.created_at > timedelta(days=1)
    if last is None or abs(last.score - result["score"]) >= 0.1 or (stale and result["assessed_count"]):
        db.session.add(ReadinessSnapshot(
            user_id=user.id, score=result["score"],
            components={c["key"]: c["score"] for c in result["components"]},
        ))
    if commit:
        db.session.commit()  # also persists whatever change the caller made before recording
    return result


def log_activity(user, kind: str, title: str, score: float | None = None, link: str = "") -> None:
    """Add an activity-feed entry and refresh the readiness snapshot in one commit."""
    db.session.add(Activity(user_id=user.id, kind=kind, title=title[:160], score=score, link=link))
    db.session.flush()
    record(user, commit=False)
    db.session.commit()


def trend(user, limit: int = 30) -> list[dict]:
    rows = user.readiness_snapshots.order_by(ReadinessSnapshot.created_at.desc()).limit(limit).all()
    return [{"date": r.created_at.strftime("%d %b"), "time": r.created_at.strftime("%d %b %Y, %H:%M"),
             "score": r.score} for r in reversed(rows)]
