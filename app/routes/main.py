from flask import Blueprint, current_app, jsonify, redirect, render_template, url_for
from flask_login import current_user

from ..extensions import db
from ..models import AptitudeQuestion, CodingProblem, InterviewQuestion

bp = Blueprint("main", __name__)


@bp.get("/")
def index():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard.index"))
    # Real counts from the question bank; nothing on the landing page is invented.
    stats = {
        "aptitude": db.session.query(AptitudeQuestion.id).count(),
        "coding": db.session.query(CodingProblem.id).count(),
        "interview": db.session.query(InterviewQuestion.id).count(),
        "factors": len(current_app.config["READINESS_WEIGHTS"]),
    }
    return render_template("pages/landing.html", stats=stats, weights=current_app.config["READINESS_WEIGHTS"])


@bp.get("/health")
def health():
    return jsonify(status="ok")
