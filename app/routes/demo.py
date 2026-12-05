from flask import Blueprint, abort, current_app, flash, redirect, url_for
from flask_login import current_user, login_user

from ..services import demo
from ..utils.ratelimit import rate_limit

bp = Blueprint("demo", __name__)


@bp.post("/demo")
@rate_limit("demo", 5, 3600)
def start():
    if not current_app.config["DEMO_ENABLED"]:
        abort(404)
    if current_user.is_authenticated:
        return redirect(url_for("dashboard.index"))
    demo.purge_expired()
    if demo.count() >= current_app.config["DEMO_MAX_ACCOUNTS"]:
        flash("The demo is at capacity right now. Create a free account instead.", "warning")
        return redirect(url_for("auth.register"))
    login_user(demo.create())
    flash("You are in a private demo account filled with sample data. It expires after 24 hours.", "info")
    return redirect(url_for("dashboard.index"))
