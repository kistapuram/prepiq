"""Progress (XP, streaks, badges), opt-in leaderboard and the public shareable profile."""
from flask import Blueprint, abort, render_template, url_for
from flask_login import current_user, login_required

from ..extensions import db
from ..models import User, UserSettings
from ..services import accounts, gamification, readiness_engine
from ..utils.http import api, json_body, ok
from ..utils.validators import ValidationError

bp = Blueprint("progress", __name__)

LEADERBOARD_SIZE = 20
LEADERBOARD_POOL = 200  # keeps the on-the-fly ranking cheap


def leaderboard() -> list[dict]:
    users = (User.query.join(UserSettings, UserSettings.user_id == User.id)
             .filter(UserSettings.on_leaderboard.is_(True), UserSettings.is_demo.is_(False))
             .limit(LEADERBOARD_POOL).all())
    rows = []
    for user in users:
        game = gamification.summary(user)
        rows.append({"id": user.id, "name": user.name, "college": user.college, "xp": game["xp"],
                     "level": game["level"], "readiness": readiness_engine.compute(user)["score"]})
    rows.sort(key=lambda r: (r["readiness"], r["xp"]), reverse=True)
    return rows[:LEADERBOARD_SIZE]


@bp.get("/progress")
@login_required
def index():
    game = gamification.summary(current_user)
    settings = accounts.settings_for(current_user)
    db.session.commit()
    return render_template(
        "pages/progress.html", game=game, heatmap=gamification.heatmap(game["per_day"]), settings=settings,
        leaders=leaderboard(),
        share_url=url_for("progress.public_profile", slug=settings.public_slug, _external=True),
    )


@bp.post("/api/progress/sharing")
@login_required
@api
def sharing():
    data = json_body()
    settings = accounts.settings_for(current_user)
    for key in ("is_public", "on_leaderboard"):
        if key in data:
            if not isinstance(data[key], bool):
                raise ValidationError({key: "Send true or false."})
            setattr(settings, key, data[key])
    if settings.is_demo:
        settings.on_leaderboard = False
    db.session.commit()
    return ok(is_public=settings.is_public, on_leaderboard=settings.on_leaderboard)


@bp.get("/u/<slug>")
def public_profile(slug):
    settings = UserSettings.query.filter_by(public_slug=slug).first()
    if settings is None or not settings.is_public:
        abort(404)
    student = settings.user
    page = render_template(
        "pages/public_profile.html", student=student, settings=settings,
        readiness=readiness_engine.compute(student), game=gamification.summary(student),
        projects=student.projects.all(), certifications=student.certifications.all(),
    )
    return page, 200, {"X-Robots-Tag": "noindex"}
