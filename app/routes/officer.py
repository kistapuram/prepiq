"""Placement officer analytics: cohort readiness, weak areas, students needing help, CSV export."""
import csv
import io
from functools import wraps

from flask import Blueprint, Response, abort, current_app, render_template, request
from flask_login import current_user, login_required
from sqlalchemy import or_

from ..extensions import db
from ..models import Activity, User, UserSettings
from ..services import accounts, readiness_engine

bp = Blueprint("officer", __name__)

COHORT_LIMIT = 500
AT_RISK_BELOW = 40
BANDS = [("0–24", 0, 25), ("25–49", 25, 50), ("50–69", 50, 70), ("70–84", 70, 85), ("85–100", 85, 101)]


def officer_required(view):
    @wraps(view)
    @login_required
    def wrapper(*args, **kwargs):
        settings = accounts.peek(current_user)
        if not settings or not settings.is_officer:
            abort(403)
        return view(*args, **kwargs)

    return wrapper


def _cohort(include_demo: bool, branch: str) -> list[dict]:
    query = (db.session.query(User).outerjoin(UserSettings, UserSettings.user_id == User.id)
             .filter(or_(UserSettings.id.is_(None), UserSettings.is_officer.is_(False))))
    if not include_demo:
        query = query.filter(or_(UserSettings.id.is_(None), UserSettings.is_demo.is_(False)))
    if branch:
        query = query.filter(User.branch == branch)
    rows = []
    for user in query.order_by(User.name).limit(COHORT_LIMIT).all():
        result = readiness_engine.compute(user)
        last = user.activities.order_by(Activity.created_at.desc()).first()
        rows.append({
            "name": user.name, "email": user.email, "branch": user.branch, "year": user.graduation_year,
            "cgpa": user.cgpa, "readiness": result["score"], "level": result["level"],
            "components": {c["key"]: c["score"] for c in result["components"]},
            "weakest": result["focus"][0]["label"] if result["focus"] else "",
            "last_active": last.created_at if last else None,
        })
    return rows


def _filters() -> tuple[bool, str]:
    return request.args.get("demo") == "1", request.args.get("branch", "")[:80]


@bp.get("/officer")
@officer_required
def index():
    include_demo, branch = _filters()
    rows = _cohort(include_demo, branch)
    size = len(rows)

    def average(values):
        return round(sum(values) / size, 1) if size else 0

    modules = sorted(
        ((readiness_engine.META[key][0], average([r["components"][key] for r in rows]))
         for key in current_app.config["READINESS_WEIGHTS"]), key=lambda item: item[1])
    bands = [(label, sum(low <= r["readiness"] < high for r in rows)) for label, low, high in BANDS]
    kpis = [
        ("Students", size),
        ("Average readiness", average([r["readiness"] for r in rows])),
        ("Ready (70+)", sum(r["readiness"] >= 70 for r in rows)),
        (f"Need support (below {AT_RISK_BELOW})", sum(r["readiness"] < AT_RISK_BELOW for r in rows)),
    ]
    branches = sorted(b for (b,) in db.session.query(User.branch).distinct().all() if b)
    return render_template(
        "pages/officer.html", students=sorted(rows, key=lambda r: r["readiness"]), kpis=kpis, modules=modules,
        bands=bands, band_max=max((n for _l, n in bands), default=0), branches=branches, branch=branch,
        include_demo=include_demo,
    )


def _safe_cell(value) -> str:
    """Stop spreadsheet programs from running user-controlled text as a formula."""
    text = "" if value is None else str(value)
    return "'" + text if text[:1] in ("=", "+", "-", "@", "\t", "\r") else text


@bp.get("/officer/export.csv")
@officer_required
def export():
    include_demo, branch = _filters()
    keys = list(current_app.config["READINESS_WEIGHTS"])
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(["Name", "Email", "Branch", "Graduation year", "CGPA", "Readiness", "Level", *keys])
    for r in _cohort(include_demo, branch):
        writer.writerow([_safe_cell(v) for v in (r["name"], r["email"], r["branch"], r["year"], r["cgpa"],
                                                 r["readiness"], r["level"], *(r["components"][k] for k in keys))])
    return Response(out.getvalue(), mimetype="text/csv; charset=utf-8",
                    headers={"Content-Disposition": 'attachment; filename="prepiq-cohort.csv"'})
