import random

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from ..extensions import db
from ..models import InterviewAnswer, InterviewQuestion, InterviewSession
from ..models.user import utcnow
from ..services import interview_engine, readiness_engine
from ..utils.http import api, fail, json_body, ok, owned_or_404
from ..utils.validators import ValidationError, clean, clean_multiline
from ..utils.ratelimit import rate_limit

bp = Blueprint("interview", __name__)

CATEGORIES = {
    "mixed": ("Full interview", "A realistic mix of HR, behavioural and technical questions"),
    "hr": ("HR round", "Motivation, strengths, goals and culture fit"),
    "behavioral": ("Behavioural round", "Situational questions answered with the STAR method"),
    "technical": ("Technical round", "Core CS: DSA, OOP, DBMS, OS, networks and web"),
}
MIN_ANSWER_CHARS = 20


def _pick_questions(category: str) -> list[int]:
    count = interview_engine.QUESTIONS_PER_SESSION
    if category != "mixed":
        ids = [q.id for q in db.session.query(InterviewQuestion.id).filter_by(category=category)]
        return random.sample(ids, min(count, len(ids)))
    # Mixed: open with HR, then behavioural, then technical, like a real interview.
    chosen = []
    for name, quota in (("hr", 1), ("behavioral", 2), ("technical", 2)):
        ids = [q.id for q in db.session.query(InterviewQuestion.id).filter_by(category=name)]
        chosen += random.sample(ids, min(quota, len(ids)))
    return chosen


def _question_payload(answer: InterviewAnswer, total: int) -> dict:
    return {"position": answer.position, "total": total, "text": answer.question.text,
            "topic": answer.question.topic, "category": CATEGORIES[answer.question.category][0]}


@bp.get("/interview")
@login_required
def index():
    sessions = current_user.interview_sessions.order_by(InterviewSession.created_at.desc()).limit(20).all()
    return render_template("pages/interview.html", categories=CATEGORIES, sessions=sessions,
                           question_count=interview_engine.QUESTIONS_PER_SESSION)


@bp.post("/interview/start")
@login_required
def start():
    category = request.form.get("category", "")
    if category not in CATEGORIES:
        flash("Choose an interview type.", "error")
        return redirect(url_for("interview.index"))
    question_ids = _pick_questions(category)
    if not question_ids:
        flash("No interview questions are available yet.", "error")
        return redirect(url_for("interview.index"))

    session = InterviewSession(user_id=current_user.id, category=category,
                               role=clean(request.form.get("role"), 80) or current_user.target_role)
    session.answers = [InterviewAnswer(question_id=qid, position=i) for i, qid in enumerate(question_ids, start=1)]
    db.session.add(session)
    db.session.commit()
    return redirect(url_for("interview.session", session_id=session.id))


@bp.get("/interview/session/<int:session_id>")
@login_required
def session(session_id):
    interview = owned_or_404(InterviewSession, session_id)
    current = interview.next_answer
    if interview.status == "completed" or current is None:
        return redirect(url_for("interview.result", session_id=interview.id))
    total = len(interview.answers)
    return render_template(
        "pages/interview_session.html", interview=interview, category_name=CATEGORIES[interview.category][0],
        state={"question": _question_payload(current, total),
               "answerUrl": url_for("interview.answer", session_id=interview.id),
               "minChars": MIN_ANSWER_CHARS, "maxChars": interview_engine.MAX_ANSWER_CHARS},
    )


@bp.post("/api/interview/<int:session_id>/answer")
@login_required
@rate_limit("ai", 40, 3600, by_user=True)
@api
def answer(session_id):
    interview = owned_or_404(InterviewSession, session_id)
    current = interview.next_answer
    if interview.status == "completed" or current is None:
        return fail("This interview is already complete.", 409,
                    redirect=url_for("interview.result", session_id=interview.id))

    text = clean_multiline(json_body().get("answer"), interview_engine.MAX_ANSWER_CHARS)
    if len(text) < MIN_ANSWER_CHARS:
        raise ValidationError({"answer": f"Write at least {MIN_ANSWER_CHARS} characters before submitting."})

    evaluation = interview_engine.evaluate(current.question, text, interview.role)
    current.answer = text
    for field, value in evaluation.items():
        setattr(current, field, value)

    upcoming = interview.next_answer
    payload = {"evaluation": current.to_dict(), "done": upcoming is None}
    if upcoming is None:
        interview.overall_score, interview.summary = interview_engine.summarize(interview)
        interview.status = "completed"
        interview.completed_at = utcnow()
        payload["redirect"] = url_for("interview.result", session_id=interview.id)
        readiness_engine.log_activity(
            current_user, "interview", f"{CATEGORIES[interview.category][0]} completed",
            interview.overall_score, payload["redirect"],
        )
    else:
        payload["next"] = _question_payload(upcoming, len(interview.answers))
        db.session.commit()
    return ok(**payload)


@bp.get("/interview/result/<int:session_id>")
@login_required
def result(session_id):
    interview = owned_or_404(InterviewSession, session_id)
    if interview.status != "completed":
        return redirect(url_for("interview.session", session_id=interview.id))
    answers = interview.answers
    averages = {
        dim: round(sum(getattr(a, dim) or 0 for a in answers) / max(1, len(answers)), 1)
        for dim in ("clarity", "relevance", "specificity")
    }
    return render_template("pages/interview_result.html", interview=interview, averages=averages,
                           category_name=CATEGORIES[interview.category][0])


@bp.delete("/api/interview/<int:session_id>")
@login_required
def delete(session_id):
    db.session.delete(owned_or_404(InterviewSession, session_id))
    db.session.flush()
    readiness_engine.record(current_user)
    return ok(message="Interview deleted.")
