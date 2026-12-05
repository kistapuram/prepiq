import os

from flask import Blueprint, Response, current_app, render_template, request, send_file, url_for
from flask_login import current_user, login_required
from werkzeug.utils import secure_filename

from ..extensions import db
from ..models import Resume
from ..services import readiness_engine, resume_analyzer, storage
from ..utils.http import fail, ok, owned_or_404
from ..utils.ratelimit import rate_limit

bp = Blueprint("resume", __name__)

MAX_RESUMES = 10


@bp.get("/resume")
@login_required
def index():
    history = current_user.resumes.order_by(Resume.created_at.desc()).all()
    selected_id = request.args.get("id", type=int)
    selected = owned_or_404(Resume, selected_id) if selected_id else (history[0] if history else None)
    return render_template("pages/resume.html", resume=selected, history=history,
                           max_mb=current_app.config["MAX_CONTENT_LENGTH"] // (1024 * 1024))


@bp.post("/api/resume")
@login_required
@rate_limit("ai", 40, 3600, by_user=True)
def upload():
    file = request.files.get("resume")
    if file is None or not file.filename:
        return fail("Choose a PDF resume to upload.", 422)
    filename = secure_filename(file.filename) or "resume.pdf"
    extension = os.path.splitext(filename)[1].lower().lstrip(".")
    if extension not in current_app.config["ALLOWED_RESUME_EXTENSIONS"]:
        return fail("Only PDF files are supported.", 415)
    if current_user.resumes.count() >= MAX_RESUMES:
        return fail(f"You can keep up to {MAX_RESUMES} resumes. Delete an old one first.", 409)

    data = file.read()
    if not data:
        return fail("The uploaded file is empty.", 422)
    try:
        text = resume_analyzer.extract_text(data)  # also verifies the PDF signature
    except resume_analyzer.ResumeError as exc:
        return fail(str(exc), 422)

    analysis = resume_analyzer.analyze(text)
    stored_name = storage.save_file(data)
    resume = Resume(user_id=current_user.id, filename=filename[:200], stored_name=stored_name, text=text, **analysis)
    db.session.add(resume)
    try:
        db.session.flush()
        readiness_engine.log_activity(current_user, "resume", f"Resume analysed: {filename[:80]}",
                                      resume.score, url_for("resume.index", id=resume.id))
    except Exception:
        db.session.rollback()
        storage.remove_file(stored_name)
        raise
    return ok(201, redirect=url_for("resume.index", id=resume.id), score=resume.score)


@bp.get("/resume/<int:resume_id>/file")
@login_required
def download_file(resume_id):
    resume = owned_or_404(Resume, resume_id)
    path = storage.path_for(resume.stored_name)
    if not os.path.exists(path):
        return render_template("pages/error.html", code=404, title="File not found",
                               message="The original file is no longer stored."), 404
    return send_file(path, mimetype="application/pdf", as_attachment=True, download_name=resume.filename)


@bp.get("/resume/<int:resume_id>/report")
@login_required
def download_report(resume_id):
    resume = owned_or_404(Resume, resume_id)
    return Response(
        resume_analyzer.build_report(resume), mimetype="text/plain; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="prepiq-resume-report-{resume.id}.txt"'},
    )


@bp.delete("/api/resume/<int:resume_id>")
@login_required
def delete(resume_id):
    resume = owned_or_404(Resume, resume_id)
    stored_name = resume.stored_name
    db.session.delete(resume)
    db.session.flush()
    readiness_engine.record(current_user)
    storage.remove_file(stored_name)
    return ok(message="Resume deleted.", redirect=url_for("resume.index"))
