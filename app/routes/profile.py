from flask import Blueprint, flash, render_template, url_for
from flask_login import current_user, login_required, logout_user

from ..extensions import db
from ..models import Certification, Project
from ..services import readiness_engine, storage
from ..services.skills import canonical
from ..utils.http import api, fail, json_body, ok, owned_or_404
from ..utils.validators import (
    ValidationError, clean, clean_multiline, current_year, parse_optional_float, parse_optional_int,
    validate_password, validate_url,
)

bp = Blueprint("profile", __name__)

MAX_PROJECTS = 12
MAX_CERTIFICATIONS = 12


@bp.get("/profile")
@login_required
def index():
    return render_template(
        "pages/profile.html",
        projects=current_user.projects.all(), certifications=current_user.certifications.all(),
        year_range=(current_year() - 10, current_year() + 6),
    )


@bp.put("/api/profile")
@login_required
@api
def update_profile():
    data = json_body()
    name = clean(data.get("name"), 80)
    if len(name) < 2:
        raise ValidationError({"name": "Enter your full name."})

    errors = {}
    for field, label in (("linkedin", "LinkedIn"), ("github", "GitHub")):
        if message := validate_url(clean(data.get(field), 200), label):
            errors[field] = message
    if errors:
        raise ValidationError(errors)

    skills, seen = [], set()
    for raw in str(data.get("skills") or "").split(","):
        skill = canonical(clean(raw, 40))
        if skill and skill.lower() not in seen:
            seen.add(skill.lower())
            skills.append(skill)

    user = current_user
    user.name = name
    user.college = clean(data.get("college"), 120)
    user.branch = clean(data.get("branch"), 80)
    user.target_role = clean(data.get("target_role"), 80)
    user.bio = clean(data.get("bio"), 400)
    user.linkedin = clean(data.get("linkedin"), 200)
    user.github = clean(data.get("github"), 200)
    user.skills = ", ".join(skills[:40])
    user.cgpa = parse_optional_float(data.get("cgpa"), "cgpa", 0, 10)
    user.graduation_year = parse_optional_int(
        data.get("graduation_year"), "graduation_year", current_year() - 10, current_year() + 6
    )
    db.session.flush()
    readiness = readiness_engine.record(user)
    return ok(message="Profile saved.", completion=user.profile_completion, readiness=readiness["score"],
              skills=user.skill_list)


# ---- Projects ---------------------------------------------------------------

def _project_fields(data: dict) -> dict:
    title = clean(data.get("title"), 120)
    link = clean(data.get("link"), 200)
    errors = {}
    if len(title) < 2:
        errors["title"] = "Give the project a title."
    if message := validate_url(link, "Project link"):
        errors["link"] = message
    if errors:
        raise ValidationError(errors)
    return {"title": title, "link": link, "description": clean_multiline(data.get("description"), 600),
            "tech_stack": clean(data.get("tech_stack"), 200)}


@bp.post("/api/projects")
@login_required
@api
def create_project():
    if current_user.projects.count() >= MAX_PROJECTS:
        return fail(f"You can add up to {MAX_PROJECTS} projects.", 409)
    project = Project(user_id=current_user.id, **_project_fields(json_body()))
    db.session.add(project)
    db.session.flush()
    readiness_engine.record(current_user)
    return ok(201, message="Project added.", project=project.to_dict())


@bp.put("/api/projects/<int:project_id>")
@login_required
@api
def update_project(project_id):
    project = owned_or_404(Project, project_id)
    for field, value in _project_fields(json_body()).items():
        setattr(project, field, value)
    db.session.commit()
    return ok(message="Project updated.", project=project.to_dict())


@bp.delete("/api/projects/<int:project_id>")
@login_required
def delete_project(project_id):
    db.session.delete(owned_or_404(Project, project_id))
    db.session.flush()
    readiness_engine.record(current_user)
    return ok(message="Project removed.")


# ---- Certifications ---------------------------------------------------------

def _certification_fields(data: dict) -> dict:
    name = clean(data.get("name"), 120)
    if len(name) < 2:
        raise ValidationError({"name": "Enter the certification name."})
    return {"name": name, "issuer": clean(data.get("issuer"), 120),
            "year": parse_optional_int(data.get("year"), "year", 2000, current_year())}


@bp.post("/api/certifications")
@login_required
@api
def create_certification():
    if current_user.certifications.count() >= MAX_CERTIFICATIONS:
        return fail(f"You can add up to {MAX_CERTIFICATIONS} certifications.", 409)
    certification = Certification(user_id=current_user.id, **_certification_fields(json_body()))
    db.session.add(certification)
    db.session.flush()
    readiness_engine.record(current_user)
    return ok(201, message="Certification added.", certification=certification.to_dict())


@bp.put("/api/certifications/<int:certification_id>")
@login_required
@api
def update_certification(certification_id):
    certification = owned_or_404(Certification, certification_id)
    for field, value in _certification_fields(json_body()).items():
        setattr(certification, field, value)
    db.session.commit()
    return ok(message="Certification updated.", certification=certification.to_dict())


@bp.delete("/api/certifications/<int:certification_id>")
@login_required
def delete_certification(certification_id):
    db.session.delete(owned_or_404(Certification, certification_id))
    db.session.flush()
    readiness_engine.record(current_user)
    return ok(message="Certification removed.")


# ---- Account ----------------------------------------------------------------

@bp.patch("/api/profile/password")
@login_required
@api
def change_password():
    data = json_body()
    if not current_user.check_password(str(data.get("current_password") or "")):
        raise ValidationError({"current_password": "Your current password is incorrect."})
    new_password = str(data.get("new_password") or "")
    if message := validate_password(new_password):
        raise ValidationError({"new_password": message})
    if new_password != str(data.get("confirm_password") or ""):
        raise ValidationError({"confirm_password": "Passwords do not match."})
    current_user.set_password(new_password)
    db.session.commit()
    return ok(message="Password updated.")


@bp.delete("/api/profile")
@login_required
@api
def delete_account():
    if not current_user.check_password(str(json_body().get("password") or "")):
        raise ValidationError({"password": "Password is incorrect."})
    user = current_user._get_current_object()
    for stored in [r.stored_name for r in user.resumes]:
        storage.remove_file(stored)
    logout_user()
    db.session.delete(user)
    db.session.commit()
    flash("Your account and all associated data have been deleted.", "info")
    return ok(redirect=url_for("main.index"))
