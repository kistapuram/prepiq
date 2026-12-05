import random
from datetime import timedelta

from flask import Blueprint, current_app, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from sqlalchemy import func

from ..extensions import db
from ..models import AptitudeAnswer, AptitudeAttempt, AptitudeQuestion
from ..models.user import utcnow
from ..services import readiness_engine
from ..utils.http import api, json_body, ok, owned_or_404

bp = Blueprint("aptitude", __name__)

CATEGORIES = {
    "quantitative": ("Quantitative", "Percentages, ratios, time & work, probability"),
    "logical": ("Logical Reasoning", "Series, coding-decoding, directions, arrangements"),
    "verbal": ("Verbal Ability", "Grammar, vocabulary, idioms, sentence correction"),
    "mixed": ("Mixed Test", "A balanced mix across all three sections"),
}
QUESTION_COUNTS = (5, 10, 15)
SUBMIT_GRACE_SECONDS = 30
HISTORY_PAGE_SIZE = 8


def _finalize(attempt: AptitudeAttempt, selections: dict[int, int]) -> None:
    """Grade the attempt on the server; the browser never receives the answer key beforehand."""
    correct = 0
    for answer in attempt.answers:
        choice = selections.get(answer.question_id)
        if isinstance(choice, int) and 0 <= choice < len(answer.question.options):
            answer.selected_index = choice
            answer.is_correct = choice == answer.question.correct_index
            correct += answer.is_correct
    attempt.correct = correct
    attempt.score = round(100 * correct / attempt.total, 1)
    attempt.completed_at = utcnow()
    attempt.duration = min(attempt.time_limit, int((attempt.completed_at - attempt.started_at).total_seconds()))
    attempt.status = "completed"
    readiness_engine.log_activity(
        current_user, "aptitude", f"{CATEGORIES[attempt.category][0]}: {correct}/{attempt.total} correct",
        attempt.score, url_for("aptitude.result", attempt_id=attempt.id),
    )


def _seconds_left(attempt: AptitudeAttempt) -> int:
    deadline = attempt.started_at + timedelta(seconds=attempt.time_limit)
    return int((deadline - utcnow()).total_seconds())


@bp.get("/aptitude")
@login_required
def index():
    counts = dict(db.session.query(AptitudeQuestion.category, func.count()).group_by(AptitudeQuestion.category))
    counts["mixed"] = sum(counts.values())

    category = request.args.get("category", "")
    page = max(1, request.args.get("page", 1, type=int))
    history = current_user.aptitude_attempts.filter_by(status="completed")
    if category in CATEGORIES:
        history = history.filter_by(category=category)
    history = history.order_by(AptitudeAttempt.completed_at.desc()).paginate(
        page=page, per_page=HISTORY_PAGE_SIZE, error_out=False)

    in_progress = current_user.aptitude_attempts.filter_by(status="in_progress").first()
    if in_progress and _seconds_left(in_progress) < -SUBMIT_GRACE_SECONDS:
        _finalize(in_progress, {})
        in_progress = None

    return render_template("pages/aptitude.html", categories=CATEGORIES, counts=counts, history=history,
                           selected_category=category, question_counts=QUESTION_COUNTS, in_progress=in_progress)


@bp.post("/aptitude/start")
@login_required
def start():
    category = request.form.get("category", "")
    count = request.form.get("count", type=int)
    if category not in CATEGORIES or count not in QUESTION_COUNTS:
        flash("Choose a valid section and number of questions.", "error")
        return redirect(url_for("aptitude.index"))

    existing = current_user.aptitude_attempts.filter_by(status="in_progress").first()
    if existing:
        if _seconds_left(existing) > 0:
            flash("You already have a test in progress.", "info")
            return redirect(url_for("aptitude.test", attempt_id=existing.id))
        _finalize(existing, {})

    query = db.session.query(AptitudeQuestion.id)
    if category != "mixed":
        query = query.filter_by(category=category)
    ids = [row.id for row in query]
    if not ids:
        flash("No questions are available for that section yet.", "error")
        return redirect(url_for("aptitude.index"))

    chosen = random.sample(ids, min(count, len(ids)))
    attempt = AptitudeAttempt(
        user_id=current_user.id, category=category, total=len(chosen),
        time_limit=len(chosen) * current_app.config["APTITUDE_SECONDS_PER_QUESTION"],
    )
    attempt.answers = [AptitudeAnswer(question_id=qid, position=i) for i, qid in enumerate(chosen, start=1)]
    db.session.add(attempt)
    db.session.commit()
    return redirect(url_for("aptitude.test", attempt_id=attempt.id))


@bp.get("/aptitude/test/<int:attempt_id>")
@login_required
def test(attempt_id):
    attempt = owned_or_404(AptitudeAttempt, attempt_id)
    if attempt.status == "completed":
        return redirect(url_for("aptitude.result", attempt_id=attempt.id))
    remaining = _seconds_left(attempt)
    if remaining <= 0:
        _finalize(attempt, {})
        flash("Time ran out before the test was submitted.", "warning")
        return redirect(url_for("aptitude.result", attempt_id=attempt.id))
    return render_template("pages/aptitude_test.html", attempt=attempt, remaining=remaining,
                           category_name=CATEGORIES[attempt.category][0])


@bp.post("/api/aptitude/<int:attempt_id>/submit")
@login_required
@api
def submit(attempt_id):
    attempt = owned_or_404(AptitudeAttempt, attempt_id)
    result_url = url_for("aptitude.result", attempt_id=attempt.id)
    if attempt.status == "completed":
        return ok(redirect=result_url)

    raw = json_body().get("answers")
    selections = {}
    if isinstance(raw, dict) and _seconds_left(attempt) >= -SUBMIT_GRACE_SECONDS:
        for key, value in raw.items():
            if str(key).isdigit() and isinstance(value, int) and not isinstance(value, bool):
                selections[int(key)] = value
    _finalize(attempt, selections)
    return ok(redirect=result_url, score=attempt.score)


@bp.get("/aptitude/result/<int:attempt_id>")
@login_required
def result(attempt_id):
    attempt = owned_or_404(AptitudeAttempt, attempt_id)
    if attempt.status != "completed":
        return redirect(url_for("aptitude.test", attempt_id=attempt.id))
    return render_template("pages/aptitude_result.html", attempt=attempt,
                           category_name=CATEGORIES[attempt.category][0])


@bp.delete("/api/aptitude/<int:attempt_id>")
@login_required
def delete(attempt_id):
    db.session.delete(owned_or_404(AptitudeAttempt, attempt_id))
    db.session.flush()
    readiness_engine.record(current_user)
    return ok(message="Attempt deleted.")
