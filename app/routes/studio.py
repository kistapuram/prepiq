"""Career Studio pages and generators."""
from flask import Blueprint, render_template, request, url_for
from flask_login import current_user, login_required

from ..extensions import db
from ..models import CareerDocument, Resume
from ..services import studio
from ..utils.http import api, fail, json_body, ok, owned_or_404
from ..utils.ratelimit import rate_limit
from ..utils.validators import ValidationError, clean, clean_multiline

bp = Blueprint("studio", __name__)

KINDS = {"cover_letter": "Cover letter", "bullets": "Bullet rewrite", "roadmap": "Study roadmap"}
MAX_DOCUMENTS = 30


def _cover_letter(data):
    company, role = clean(data.get("company"), 80), clean(data.get("role"), 80)
    description = clean_multiline(data.get("job_description"), 8000)
    errors = {}
    if len(company) < 2:
        errors["company"] = "Enter the company name."
    if len(role) < 2:
        errors["role"] = "Enter the role."
    if len(description) < 40:
        errors["job_description"] = "Paste at least a few lines of the job description."
    if errors:
        raise ValidationError(errors)
    resume = current_user.resumes.order_by(Resume.created_at.desc()).first()
    content, engine = studio.cover_letter(current_user, company, role, description, resume.text if resume else "")
    return f"{role} at {company}", content, engine


def _bullets(data):
    bullets = clean_multiline(data.get("bullets"), 3000)
    if len(bullets) < 10:
        raise ValidationError({"bullets": "Paste at least one resume bullet."})
    content, engine = studio.improve_bullets(bullets, current_user.target_role)
    return bullets.splitlines()[0][:80], content, engine


def _roadmap(data):
    try:
        weeks = int(data.get("weeks"))
    except (TypeError, ValueError):
        weeks = 0
    if weeks not in (2, 4, 8):
        raise ValidationError({"weeks": "Choose 2, 4 or 8 weeks."})
    content, engine = studio.roadmap(current_user, weeks)
    return f"{weeks}-week roadmap", content, engine


GENERATORS = {"cover_letter": _cover_letter, "bullets": _bullets, "roadmap": _roadmap}


@bp.get("/studio")
@login_required
def index():
    history = current_user.career_documents.order_by(CareerDocument.id.desc()).all()
    selected_id = request.args.get("id", type=int)
    selected = owned_or_404(CareerDocument, selected_id) if selected_id else None
    return render_template("pages/studio.html", kinds=KINDS, history=history, selected=selected)


@bp.post("/api/studio/<kind>")
@login_required
@rate_limit("ai", 40, 3600, by_user=True)
@api
def generate(kind):
    if kind not in GENERATORS:
        return fail("Unknown tool.", 404)
    title, content, engine = GENERATORS[kind](json_body())
    row = CareerDocument(user_id=current_user.id, kind=kind, title=title[:160], content=content, engine=engine[:40])
    db.session.add(row)
    db.session.flush()
    for old in current_user.career_documents.order_by(CareerDocument.id.desc()).offset(MAX_DOCUMENTS).all():
        db.session.delete(old)
    db.session.commit()
    return ok(201, redirect=url_for("studio.index", id=row.id))


@bp.delete("/api/studio/<int:document_id>")
@login_required
def delete(document_id):
    db.session.delete(owned_or_404(CareerDocument, document_id))
    db.session.commit()
    return ok(message="Document deleted.", redirect=url_for("studio.index"))
