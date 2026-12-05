"""XP, levels, streaks, badges and the activity heatmap, all derived from real activity."""
from collections import Counter
from datetime import date, timedelta

from flask import current_app

from ..extensions import db
from ..models import Activity, CodingProblem, Submission
from ..models.coding import DIFFICULTY_POINTS
from ..models.user import utcnow

XP_PER_LEVEL = 250
HEATMAP_WEEKS = 26


def local_date(value) -> date:
    return (value + timedelta(minutes=current_app.config["TZ_OFFSET_MINUTES"])).date()


def today() -> date:
    return local_date(utcnow())


def streaks(days: set[date], now: date) -> tuple[int, int]:
    """(current, longest). The current streak survives until a whole day is missed."""
    longest = run = 0
    previous = None
    for day in sorted(days):
        run = run + 1 if previous and day - previous == timedelta(days=1) else 1
        longest = max(longest, run)
        previous = day
    current = 0
    cursor = now if now in days else now - timedelta(days=1)
    while cursor in days:
        current += 1
        cursor -= timedelta(days=1)
    return current, longest


def _stats(user) -> dict:
    tests = user.aptitude_attempts.filter_by(status="completed").all()
    interviews = user.interview_sessions.filter_by(status="completed").all()
    solved = (db.session.query(CodingProblem.id, CodingProblem.difficulty)
              .join(Submission, Submission.problem_id == CodingProblem.id)
              .filter(Submission.user_id == user.id, Submission.status == "accepted").distinct().all())
    resumes = [r.score for r in user.resumes]
    return {
        "tests": len(tests),
        "best_test": max((t.score for t in tests), default=0),
        "solved": len(solved),
        "hard_solved": sum(d == "hard" for _id, d in solved),
        "points": sum(DIFFICULTY_POINTS.get(d, 1) for _id, d in solved),
        "interviews": len(interviews),
        "best_interview": max((s.overall_score or 0 for s in interviews), default=0),
        "resumes": len(resumes),
        "best_resume": max(resumes, default=0),
        "matches": user.job_matches.count(),
        "applications": len(user.applications.all()),
        "projects": user.projects.count(),
    }


def _xp(s: dict) -> int:
    # Resume, match, application and project XP is capped so repetition cannot farm it.
    return (s["tests"] * 25 + s["points"] * 30 + s["interviews"] * 40 + min(s["resumes"], 3) * 25
            + min(s["matches"], 10) * 10 + min(s["applications"], 20) * 5 + min(s["projects"], 5) * 15)


# (icon, name, description, stat, target)
BADGES = [
    ("brain", "First Test", "Complete an aptitude test", "tests", 1),
    ("bolt", "Sharp Mind", "Score 80+ on an aptitude test", "best_test", 80),
    ("code", "Hello, World", "Solve your first problem", "solved", 1),
    ("layers", "Problem Crusher", "Solve 10 problems", "solved", 10),
    ("award", "Hard Mode", "Solve a hard problem", "hard_solved", 1),
    ("mic", "Ice Breaker", "Finish a mock interview", "interviews", 1),
    ("sparkles", "Smooth Talker", "Score 75+ in a mock interview", "best_interview", 75),
    ("file", "Resume Ready", "Score 75+ on your resume", "best_resume", 75),
    ("target", "Job Hunter", "Track 5 applications", "applications", 5),
    ("trend", "On Fire", "Keep a 7-day streak", "longest_streak", 7),
]


def summary(user) -> dict:
    stats = _stats(user)
    rows = user.activities.with_entities(Activity.created_at).all()
    per_day = Counter(local_date(created) for (created,) in rows)
    current, longest = streaks(set(per_day), today())
    stats["longest_streak"] = longest
    xp = _xp(stats)
    badges = [
        {"icon": icon, "name": name, "description": text, "earned": stats[key] >= target,
         "value": min(int(stats[key]), target), "target": target}
        for icon, name, text, key, target in BADGES
    ]
    return {
        "xp": xp, "level": xp // XP_PER_LEVEL + 1, "level_xp": xp % XP_PER_LEVEL, "level_size": XP_PER_LEVEL,
        "streak": current, "longest_streak": longest, "active_days": len(per_day),
        "badges": badges, "earned": sum(b["earned"] for b in badges), "per_day": per_day,
    }


def heatmap(per_day: Counter, weeks: int = HEATMAP_WEEKS) -> list[list[dict | None]]:
    """Columns of 7 days (Monday first), oldest week first; days in the future are None."""
    now = today()
    start = now - timedelta(days=now.weekday(), weeks=weeks - 1)
    grid = []
    for week in range(weeks):
        column = []
        for offset in range(7):
            day = start + timedelta(weeks=week, days=offset)
            count = per_day.get(day, 0)
            column.append(None if day > now else
                          {"date": day.strftime("%d %b %Y"), "count": count, "level": min(4, count)})
        grid.append(column)
    return grid
