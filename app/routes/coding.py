from flask import Blueprint, abort, current_app, render_template, request, url_for
from flask_login import current_user, login_required
from sqlalchemy import or_

from ..extensions import db
from ..models import CodingProblem, Submission
from ..services import code_runner, readiness_engine
from ..utils.http import api, fail, json_body, ok
from ..utils.validators import ValidationError, clean
from ..utils.ratelimit import rate_limit

bp = Blueprint("coding", __name__)

DIFFICULTIES = ("easy", "medium", "hard")
STATUS_LABELS = {
    "accepted": "Accepted", "wrong_answer": "Wrong answer", "runtime_error": "Runtime error",
    "timeout": "Time limit exceeded",
}


def _problem_or_404(slug: str) -> CodingProblem:
    problem = CodingProblem.query.filter_by(slug=slug).first()
    if problem is None:
        abort(404)
    return problem


def _solved_ids() -> set[int]:
    rows = current_user.submissions.filter_by(status="accepted").with_entities(Submission.problem_id).distinct()
    return {problem_id for (problem_id,) in rows}


def _attempted_ids() -> set[int]:
    return {pid for (pid,) in current_user.submissions.with_entities(Submission.problem_id).distinct()}


def _payload() -> tuple[str, str]:
    data = json_body()
    language = str(data.get("language") or "")
    code = str(data.get("code") or "")
    if language not in code_runner.LANGUAGES:
        raise ValidationError({"language": "Choose a supported language."})
    if not code.strip():
        raise ValidationError({"code": "Write some code before running."})
    if len(code) > current_app.config["CODE_MAX_LENGTH"]:
        raise ValidationError({"code": "Your code is too long."})
    return language, code


@bp.get("/coding")
@login_required
def index():
    search = clean(request.args.get("q"), 60)
    difficulty = request.args.get("difficulty", "")
    topic = request.args.get("topic", "")
    status = request.args.get("status", "")

    solved, attempted = _solved_ids(), _attempted_ids()
    query = CodingProblem.query
    if search:
        like = f"%{search}%"
        query = query.filter(or_(CodingProblem.title.ilike(like), CodingProblem.topic.ilike(like)))
    if difficulty in DIFFICULTIES:
        query = query.filter_by(difficulty=difficulty)
    if topic:
        query = query.filter_by(topic=topic)
    if status == "solved":
        query = query.filter(CodingProblem.id.in_(solved))
    elif status == "unsolved":
        query = query.filter(CodingProblem.id.notin_(solved))

    problems = query.order_by(CodingProblem.id).all()
    all_problems = CodingProblem.query.with_entities(CodingProblem.id, CodingProblem.difficulty).all()
    progress = {
        d: {"solved": sum(1 for pid, diff in all_problems if diff == d and pid in solved),
            "total": sum(1 for _pid, diff in all_problems if diff == d)}
        for d in DIFFICULTIES
    }
    topics = [t for (t,) in db.session.query(CodingProblem.topic).distinct().order_by(CodingProblem.topic)]
    return render_template(
        "pages/coding.html", problems=problems, solved=solved, attempted=attempted, progress=progress,
        topics=topics, difficulties=DIFFICULTIES, total=len(all_problems),
        filters={"q": search, "difficulty": difficulty, "topic": topic, "status": status},
    )


@bp.get("/coding/<slug>")
@login_required
def detail(slug):
    problem = _problem_or_404(slug)
    languages = code_runner.available_languages()
    history = (current_user.submissions.filter_by(problem_id=problem.id)
               .order_by(Submission.created_at.desc()).limit(10).all())
    last = history[0] if history else None
    return render_template(
        "pages/coding_problem.html", problem=problem, languages=languages, history=history,
        status_labels=STATUS_LABELS, solved=any(s.status == "accepted" for s in history),
        editor={
            "starter": problem.starter_code,
            "lastLanguage": last.language if last and last.language in languages else next(iter(languages), ""),
            "lastCode": last.code if last else "",
            "runUrl": url_for("coding.run", slug=problem.slug),
            "submitUrl": url_for("coding.submit", slug=problem.slug),
            "modes": {key: spec["mode"] for key, spec in languages.items()},
            "statusLabels": STATUS_LABELS,
        },
    )


@bp.post("/api/coding/<slug>/run")
@login_required
@rate_limit("code", 60, 600, by_user=True)
@api
def run(slug):
    """Run against the visible sample cases only; nothing is saved."""
    problem = _problem_or_404(slug)
    language, code = _payload()
    try:
        outcome = code_runner.judge(language, code, problem.samples)
    except code_runner.RunnerUnavailable as exc:
        return fail(str(exc), 503)
    return ok(result=outcome)


@bp.post("/api/coding/<slug>/submit")
@login_required
@rate_limit("code", 60, 600, by_user=True)
@api
def submit(slug):
    """Judge against every test case (hidden ones included) and record the submission."""
    problem = _problem_or_404(slug)
    language, code = _payload()
    try:
        outcome = code_runner.judge(language, code, problem.test_cases)
    except code_runner.RunnerUnavailable as exc:
        return fail(str(exc), 503)

    first_solve = outcome["status"] == "accepted" and problem.id not in _solved_ids()
    submission = Submission(
        user_id=current_user.id, problem_id=problem.id, language=language, code=code,
        status=outcome["status"], passed=outcome["passed"], total=outcome["total"], runtime_ms=outcome["runtime_ms"],
    )
    db.session.add(submission)
    db.session.flush()
    if first_solve:
        readiness_engine.log_activity(current_user, "coding", f"Solved {problem.title} ({problem.difficulty})",
                                      None, url_for("coding.detail", slug=problem.slug))
    else:
        readiness_engine.record(current_user)
    return ok(result=outcome, submission=submission.to_dict(), first_solve=first_solve)
