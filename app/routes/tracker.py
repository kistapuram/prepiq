"""Job application tracker (Kanban board)."""
from datetime import date

from flask import Blueprint, render_template, url_for
from flask_login import current_user, login_required

from ..extensions import db
from ..models import APPLICATION_STAGES, JobApplication
from ..services import gamification
from ..utils.http import api, fail, json_body, ok, owned_or_404
from ..utils.validators import ValidationError, clean, clean_multiline, validate_url

bp = Blueprint("tracker", __name__)

MAX_APPLICATIONS = 100


def _stage(value) -> str:
    if not isinstance(value, str) or value not in APPLICATION_STAGES:
        raise ValidationError({"stage": "Choose a valid stage."})
    return value


def _deadline(value) -> date | None:
    if not value:
        return None
    try:
        return date.fromisoformat(str(value))
    except ValueError:
        raise ValidationError({"deadline": "Enter a valid date."})


@bp.get("/applications")
@login_required
def index():
    rows = current_user.applications.order_by(JobApplication.updated_at.desc()).all()
    columns = {key: [r for r in rows if r.stage == key] for key in APPLICATION_STAGES}
    sent = [r for r in rows if r.stage != "wishlist"]
    progressed = [r for r in sent if r.stage in ("assessment", "interview", "offer")]
    stats = [
        ("Tracked", len(rows)), ("Applied", len(sent)),
        ("Progress rate", f"{round(100 * len(progressed) / len(sent))}%" if sent else "–"),
        ("Offers", len(columns["offer"])),
    ]
    return render_template("pages/tracker.html", stages=APPLICATION_STAGES, columns=columns, stats=stats,
                           today=gamification.today(), total=len(rows))


@bp.post("/api/applications")
@login_required
@api
def create():
    data = json_body()
    company, role = clean(data.get("company"), 100), clean(data.get("role"), 100)
    link = clean(data.get("link"), 300)
    errors = {}
    if len(company) < 2:
        errors["company"] = "Enter the company name."
    if len(role) < 2:
        errors["role"] = "Enter the role."
    if message := validate_url(link):
        errors["link"] = message
    if errors:
        raise ValidationError(errors)
    if len(current_user.applications.all()) >= MAX_APPLICATIONS:
        return fail(f"You can track up to {MAX_APPLICATIONS} applications.", 409)
    row = JobApplication(user_id=current_user.id, company=company, role=role, link=link,
                         stage=_stage(data.get("stage") or "wishlist"), deadline=_deadline(data.get("deadline")),
                         notes=clean_multiline(data.get("notes"), 600))
    db.session.add(row)
    db.session.commit()
    return ok(201, id=row.id)


@bp.patch("/api/applications/<int:application_id>")
@login_required
@api
def move(application_id):
    row = owned_or_404(JobApplication, application_id)
    row.stage = _stage(json_body().get("stage"))
    db.session.commit()
    return ok(stage=row.stage)


@bp.delete("/api/applications/<int:application_id>")
@login_required
def delete(application_id):
    db.session.delete(owned_or_404(JobApplication, application_id))
    db.session.commit()
    return ok(message="Application removed.", redirect=url_for("tracker.index"))
