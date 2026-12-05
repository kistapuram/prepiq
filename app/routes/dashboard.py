from flask import Blueprint, render_template
from flask_login import current_user, login_required

from ..models import Activity, Submission
from ..services import readiness_engine

bp = Blueprint("dashboard", __name__)


@bp.get("/dashboard")
@login_required
def index():
    readiness = readiness_engine.compute(current_user)
    by_key = {c["key"]: c for c in readiness["components"]}
    solved = (current_user.submissions.filter_by(status="accepted")
              .with_entities(Submission.problem_id).distinct().count())
    kpis = [
        {"label": "Aptitude tests", "value": current_user.aptitude_attempts.filter_by(status="completed").count(),
         "meta": by_key["aptitude"], "icon": "brain"},
        {"label": "Problems solved", "value": solved, "meta": by_key["coding"], "icon": "code"},
        {"label": "Resume score", "value": round(by_key["resume"]["score"]) if by_key["resume"]["assessed"] else None,
         "meta": by_key["resume"], "icon": "file"},
        {"label": "Mock interviews", "value": current_user.interview_sessions.filter_by(status="completed").count(),
         "meta": by_key["interview"], "icon": "mic"},
    ]
    activities = current_user.activities.order_by(Activity.created_at.desc()).limit(8).all()
    return render_template(
        "pages/dashboard.html", readiness=readiness, kpis=kpis, activities=activities,
        trend=readiness_engine.trend(current_user),
    )
