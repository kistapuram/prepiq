"""One-click demo accounts: a private, throw-away student pre-filled with sample history.

Every visitor gets their own account, so one visitor cannot spoil the demo for another.
Analysis results come from the built-in analyzers, so creating a demo uses no API quota.
"""
import random
import secrets
from datetime import timedelta

from ..extensions import db
from ..models import (
    Activity, AptitudeAnswer, AptitudeAttempt, AptitudeQuestion, Certification, CodingProblem, InterviewAnswer,
    InterviewQuestion, InterviewSession, JobApplication, JobMatch, Project, ReadinessSnapshot, Resume, Submission,
    User, UserSettings,
)
from ..models.user import utcnow
from . import interview_engine, job_matcher, readiness_engine, resume_analyzer, storage
from .skills import canonical

EMAIL_DOMAIN = "demo.prepiq.invalid"
LIFETIME = timedelta(hours=24)

RESUME_TEXT = """Sample Student
sample.student@example.com | +91 90000 00000 | linkedin.com/in/sample-student | github.com/sample-student
Summary
Final-year computer science student focused on backend development.
Education
B.Tech in Computer Science, 2023 - 2027, CGPA 8.4
Technical Skills
Python, Flask, SQL, MySQL, JavaScript, HTML, CSS, Git, REST API, Data Structures
Projects
Library Portal - Built a Flask and MySQL web app used by 300 students to reserve books.
Reduced page load time by 40% by optimizing SQL queries and adding caching.
Expense Tracker - Developed a JavaScript dashboard that visualises monthly spending.
Experience
Software Intern, Example Labs - Developed 12 REST API endpoints in Python.
Automated regression tests, which improved release confidence for a team of 5.
Achievements
Won first place among 60 teams at the college hackathon.
"""

JOB_DESCRIPTION = (
    "We are hiring a Software Engineer Intern. You will build backend services in Python and Flask, "
    "write SQL queries, and ship features with Git. Experience with Docker, AWS and React is a plus."
)

ANSWER = (
    "In my second-year project I worked in a team of 4 on a library portal. First, I designed the database "
    "schema, then I implemented the REST API in Python and Flask. For example, I reduced the response time by "
    "40% by adding an index. As a result 300 students used it, and I learned to explain trade-offs clearly."
)


def purge_expired() -> int:
    cutoff = utcnow() - LIFETIME
    expired = (User.query.join(UserSettings, UserSettings.user_id == User.id)
               .filter(UserSettings.is_demo.is_(True), User.created_at < cutoff).limit(50).all())
    for user in expired:
        for resume in user.resumes:
            storage.remove_file(resume.stored_name)
        db.session.delete(user)
    db.session.commit()
    return len(expired)


def count() -> int:
    return UserSettings.query.filter_by(is_demo=True).count()


def _ago(days: int, hours: int = 0):
    return utcnow() - timedelta(days=days, hours=hours)


def create() -> User:
    rng = random.Random(secrets.randbits(32))
    user = User(
        name="Demo Student", email=f"demo-{secrets.token_hex(8)}@{EMAIL_DOMAIN}",
        college="Sample Institute of Technology", branch="Computer Science", graduation_year=utcnow().year + 1,
        cgpa=8.4, target_role="Backend Developer", skills="Python, Flask, SQL, JavaScript, Git, REST API",
        github="https://github.com/sample-student", bio="Sample profile used to explore PrepIQ.",
    )
    user.set_password(secrets.token_urlsafe(32))  # nobody signs in with a password
    db.session.add(user)
    db.session.flush()
    db.session.add_all([
        UserSettings(user=user, is_demo=True, public_slug=secrets.token_urlsafe(9)),
        Project(user_id=user.id, title="Library Portal", tech_stack="Python, Flask, MySQL",
                description="Built a book reservation app used by 300 students"),
        Project(user_id=user.id, title="Expense Tracker", tech_stack="JavaScript, Chart.js",
                description="Developed a dashboard that visualises monthly spending"),
        Certification(user_id=user.id, name="Python Basics (sample)", issuer="Example Academy", year=utcnow().year),
    ])
    _aptitude(user, rng)
    _coding(user)
    _resume_and_match(user)
    _interview(user)
    _applications(user)
    for offset in (0, 1, 2, 3, 4, 7, 9, 10, 15):
        db.session.add(Activity(user_id=user.id, kind="profile", title="Daily practice (sample)",
                                link="/progress", created_at=_ago(offset)))
    db.session.flush()
    final = readiness_engine.compute(user)
    for days, share in ((18, 0.35), (14, 0.5), (10, 0.62), (7, 0.74), (4, 0.86), (1, 0.95), (0, 1.0)):
        db.session.add(ReadinessSnapshot(
            user_id=user.id, score=round(final["score"] * share, 1), created_at=_ago(days),
            components={c["key"]: round(c["score"] * share, 1) for c in final["components"]},
        ))
    db.session.commit()
    return user


def _aptitude(user, rng):
    questions = AptitudeQuestion.query.all()
    for days, correct_share in ((16, 0.5), (8, 0.7), (2, 0.8)):
        chosen = rng.sample(questions, min(10, len(questions)))
        right = round(len(chosen) * correct_share)
        attempt = AptitudeAttempt(
            user_id=user.id, category="mixed", total=len(chosen), correct=right, status="completed",
            score=round(100 * right / len(chosen), 1), time_limit=len(chosen) * 60, duration=len(chosen) * 38,
            started_at=_ago(days, 1), completed_at=_ago(days),
        )
        attempt.answers = [
            AptitudeAnswer(question_id=q.id, position=i + 1, is_correct=i < right,
                           selected_index=q.correct_index if i < right else (q.correct_index + 1) % len(q.options))
            for i, q in enumerate(chosen)
        ]
        db.session.add(attempt)
        db.session.flush()
        db.session.add(Activity(user_id=user.id, kind="aptitude", title="Mixed aptitude test", score=attempt.score,
                                link=f"/aptitude/result/{attempt.id}", created_at=_ago(days)))


def _coding(user):
    easy = CodingProblem.query.filter_by(difficulty="easy").order_by(CodingProblem.id).limit(3).all()
    medium = CodingProblem.query.filter_by(difficulty="medium").order_by(CodingProblem.id).limit(2).all()
    for index, problem in enumerate(easy + medium):
        days = max(0, 12 - 2 * index)
        db.session.add(Submission(
            user_id=user.id, problem_id=problem.id, language="python", status="accepted",
            code="# Sample submission created for the demo account\n", passed=len(problem.test_cases),
            total=len(problem.test_cases), runtime_ms=40, created_at=_ago(days),
        ))
        db.session.add(Activity(user_id=user.id, kind="coding", title=f"Solved {problem.title}"[:160], score=100,
                                link=f"/coding/{problem.slug}", created_at=_ago(days)))


def _resume_and_match(user):
    analysis = resume_analyzer._builtin(RESUME_TEXT)
    resume = Resume(user_id=user.id, filename="sample-resume.pdf", stored_name=f"{secrets.token_hex(16)}.pdf",
                    text=RESUME_TEXT, created_at=_ago(5), **analysis)
    db.session.add(resume)
    db.session.flush()
    have = set(analysis["skills"]) | {canonical(s) for s in user.skill_list}
    result = job_matcher._builtin(RESUME_TEXT, have, JOB_DESCRIPTION)
    match = JobMatch(user_id=user.id, resume_id=resume.id, job_title="Software Engineer Intern",
                     job_description=JOB_DESCRIPTION, created_at=_ago(3), **result)
    db.session.add(match)
    db.session.flush()
    db.session.add_all([
        Activity(user_id=user.id, kind="resume", title="Resume analysed: sample-resume.pdf", score=resume.score,
                 link=f"/resume?id={resume.id}", created_at=_ago(5)),
        Activity(user_id=user.id, kind="job_match", title="Matched: Software Engineer Intern",
                 score=match.match_percent, link="/job-match", created_at=_ago(3)),
    ])


def _interview(user):
    questions = InterviewQuestion.query.filter_by(category="behavioral").limit(3).all()
    session = InterviewSession(user_id=user.id, category="behavioral", role=user.target_role,
                               created_at=_ago(1, 1), completed_at=_ago(1), status="completed")
    for position, question in enumerate(questions, start=1):
        evaluation = interview_engine._builtin(question, ANSWER)
        session.answers.append(InterviewAnswer(question=question, position=position, answer=ANSWER, **evaluation))
    db.session.add(session)
    db.session.flush()
    session.overall_score, session.summary = interview_engine.summarize(session)
    db.session.add(Activity(user_id=user.id, kind="interview", title="Behavioural round completed",
                            score=session.overall_score, link=f"/interview/result/{session.id}", created_at=_ago(1)))


def _applications(user):
    today = utcnow().date()
    for company, role, stage, days in (
        ("Example Labs", "Backend Intern", "offer", None), ("Sample Systems", "Software Engineer", "interview", 4),
        ("Demo Cloud", "Graduate Developer", "assessment", 2), ("Placeholder Tech", "Python Developer", "applied", None),
        ("Mock Analytics", "Data Engineer", "wishlist", 12), ("Test Dynamics", "SDE Trainee", "rejected", None),
    ):
        db.session.add(JobApplication(user_id=user.id, company=company, role=role, stage=stage,
                                      deadline=today + timedelta(days=days) if days else None))
