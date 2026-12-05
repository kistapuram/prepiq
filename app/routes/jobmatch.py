from flask import Blueprint, render_template, request, url_for
from flask_login import current_user, login_required

from ..extensions import db
from ..models import JobMatch, Resume
from ..services import job_matcher, readiness_engine
from ..utils.http import api, json_body, ok, owned_or_404
from ..utils.validators import ValidationError, clean, clean_multiline
from ..utils.ratelimit import rate_limit

bp = Blueprint("jobmatch", __name__)

MAX_JD_CHARS = 12000
MAX_SAVED_MATCHES = 30


@bp.get("/job-match")
@login_required
def index():
    resumes = current_user.resumes.order_by(Resume.created_at.desc()).all()
    history = current_user.job_matches.order_by(JobMatch.created_at.desc()).limit(MAX_SAVED_MATCHES).all()
    selected_id = request.args.get("id", type=int)
    selected = owned_or_404(JobMatch, selected_id) if selected_id else None
    return render_template("pages/job_match.html", resumes=resumes, history=history, match=selected,
                           min_chars=job_matcher.MIN_JD_CHARS, max_chars=MAX_JD_CHARS)


@bp.post("/api/job-match")
@login_required
@rate_limit("ai", 40, 3600, by_user=True)
@api
def create():
    data = json_body()
    description = clean_multiline(data.get("job_description"), MAX_JD_CHARS)
    if len(description) < job_matcher.MIN_JD_CHARS:
        raise ValidationError({
            "job_description": f"Paste the full job description (at least {job_matcher.MIN_JD_CHARS} characters)."
        })

    resume_id = data.get("resume_id")
    if not isinstance(resume_id, int):
        raise ValidationError({"resume_id": "Choose which resume to match."})
    resume = owned_or_404(Resume, resume_id)

    result = job_matcher.match(resume.text, current_user.skill_list, description)
    match = JobMatch(user_id=current_user.id, resume_id=resume.id, job_title=clean(data.get("job_title"), 120),
                     job_description=description, **result)
    db.session.add(match)
    db.session.flush()
    readiness_engine.log_activity(
        current_user, "job_match", f"Job match: {match.job_title or 'Untitled role'}",
        match.match_percent, url_for("jobmatch.index", id=match.id),
    )
    return ok(201, redirect=url_for("jobmatch.index", id=match.id), match_percent=match.match_percent)


@bp.delete("/api/job-match/<int:match_id>")
@login_required
def delete(match_id):
    db.session.delete(owned_or_404(JobMatch, match_id))
    db.session.flush()
    readiness_engine.record(current_user)
    return ok(message="Job match deleted.", redirect=url_for("jobmatch.index"))
