from flask import Blueprint, Response, render_template
from flask_login import current_user, login_required

from ..models.user import utcnow
from ..services import readiness_engine
from ..utils.http import ok

bp = Blueprint("readiness", __name__)


@bp.get("/readiness")
@login_required
def index():
    return render_template("pages/readiness.html", readiness=readiness_engine.compute(current_user),
                           trend=readiness_engine.trend(current_user))


@bp.post("/api/readiness/refresh")
@login_required
def refresh():
    result = readiness_engine.record(current_user)
    return ok(score=result["score"], level=result["level"], message="Readiness score recalculated.")


@bp.get("/readiness/report")
@login_required
def report():
    """Downloadable plain-text readiness report."""
    result = readiness_engine.compute(current_user)
    rule = "=" * 68
    lines = [
        rule, "PrepIQ - Placement Readiness Report", rule,
        f"Student   : {current_user.name}",
        f"Generated : {utcnow().strftime('%d %b %Y, %H:%M')} UTC",
        f"Score     : {result['score']} / 100  ({result['level']})", "",
        f"{'Component':<18}{'Score':>7}{'Weight':>9}{'Points':>9}   Basis", "-" * 68,
    ]
    for c in result["components"]:
        score = f"{c['score']:.0f}" if c["assessed"] else "-"
        lines.append(f"{c['label']:<18}{score:>7}{c['weight']:>8}%{c['contribution']:>9.1f}   {c['basis']}")
    lines += ["", "RECOMMENDED NEXT STEPS", "-" * 68]
    lines += [f"  {i}. {c['action']} (up to +{c['max_gain']:.1f} points)" for i, c in enumerate(result["focus"], 1)] \
        or ["  All components are at full score."]
    return Response(
        "\n".join(lines) + "\n", mimetype="text/plain; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="prepiq-readiness-report.txt"'},
    )
