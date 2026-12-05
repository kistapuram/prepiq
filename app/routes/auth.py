from urllib.parse import urlparse

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required, login_user, logout_user
from sqlalchemy.exc import IntegrityError

from ..extensions import db
from ..models import User
from ..utils.validators import clean, validate_email, validate_password
from ..utils.ratelimit import rate_limit

bp = Blueprint("auth", __name__)


def _safe_next(target: str | None) -> str:
    """Only follow same-site relative redirects."""
    if target:
        parsed = urlparse(target)
        if not parsed.netloc and not parsed.scheme and target.startswith("/") and not target.startswith("//"):
            return target
    return url_for("dashboard.index")


@bp.route("/register", methods=["GET", "POST"])
@rate_limit("register", 10, 3600)
def register():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard.index"))

    errors, form = {}, {}
    if request.method == "POST":
        form = {"name": clean(request.form.get("name"), 80), "email": clean(request.form.get("email"), 120).lower()}
        password = request.form.get("password", "")

        if len(form["name"]) < 2:
            errors["name"] = "Enter your full name."
        if message := validate_email(form["email"]):
            errors["email"] = message
        elif db.session.query(User.id).filter_by(email=form["email"]).first():
            errors["email"] = "An account with this email already exists."
        if message := validate_password(password):
            errors["password"] = message
        elif password != request.form.get("confirm_password", ""):
            errors["confirm_password"] = "Passwords do not match."

        if not errors:
            user = User(name=form["name"], email=form["email"])
            user.set_password(password)
            db.session.add(user)
            try:
                db.session.commit()
            except IntegrityError:  # lost a race with an identical registration
                db.session.rollback()
                errors["email"] = "An account with this email already exists."
            else:
                login_user(user)
                flash("Welcome to PrepIQ! Complete your profile to sharpen your readiness score.", "success")
                return redirect(url_for("profile.index"))

    return render_template("pages/register.html", errors=errors, form=form), (422 if errors else 200)


@bp.route("/login", methods=["GET", "POST"])
@rate_limit("login", 10, 300)
def login():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard.index"))

    errors, form = {}, {}
    if request.method == "POST":
        form = {"email": clean(request.form.get("email"), 120).lower()}
        password = request.form.get("password", "")
        if not form["email"] or not password:
            errors["form"] = "Enter your email and password."
        else:
            user = User.query.filter_by(email=form["email"]).first()
            if user and user.check_password(password):
                login_user(user, remember=request.form.get("remember") == "on")
                return redirect(_safe_next(request.args.get("next")))
            errors["form"] = "Incorrect email or password."

    return render_template("pages/login.html", errors=errors, form=form), (401 if errors else 200)


@bp.post("/logout")
@login_required
def logout():
    logout_user()
    flash("You have been signed out.", "info")
    return redirect(url_for("main.index"))
