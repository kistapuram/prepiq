"""Demo accounts, gamification, sharing, tracker, studio, officer dashboard and deployment hardening."""
import io
import urllib.error
from datetime import date, timedelta

import pytest

from app import create_app
from app.extensions import db
from app.models import CareerDocument, JobApplication, User, UserSettings
from app.models.user import utcnow
from app.services import code_runner, demo, gamification, llm
from app.utils import ratelimit
from config import TestConfig, _database_url

from .conftest import JOB_DESCRIPTION, PASSWORD, register, upload_resume

DEMO_PAGES = ["/dashboard", "/progress", "/applications", "/studio", "/resume", "/job-match", "/interview",
              "/readiness", "/aptitude", "/coding", "/assistant", "/profile"]


def settings_of(app, email="asha@example.com"):
    with app.app_context():
        user = User.query.filter_by(email=email).one()
        return UserSettings.query.filter_by(user_id=user.id).one()


def test_demo_creates_a_filled_private_account(app, client):
    assert client.post("/demo").status_code == 302
    for path in DEMO_PAGES:
        assert client.get(path).status_code == 200, path
    second = app.test_client()
    second.post("/demo")
    with app.app_context():
        assert demo.count() == 2
        for user in User.query.all():
            assert user.applications.count() == 6
            assert user.resumes.count() == 1
            assert gamification.summary(user)["streak"] >= 5


def test_demo_result_pages_render(app, client):
    client.post("/demo")
    with app.app_context():
        user = User.query.one()
        attempt = user.aptitude_attempts.first().id
        interview = user.interview_sessions.first().id
        resume = user.resumes.first().id
    assert client.get(f"/aptitude/result/{attempt}").status_code == 200
    assert client.get(f"/interview/result/{interview}").status_code == 200
    assert client.get(f"/resume/{resume}/file").status_code == 404  # no file behind the sample resume


def test_expired_demo_accounts_are_removed_with_their_data(app, client):
    client.post("/demo")
    with app.app_context():
        User.query.one().created_at = utcnow() - timedelta(days=2)
        db.session.commit()
        assert demo.purge_expired() == 1
        assert User.query.count() == UserSettings.query.count() == JobApplication.query.count() == 0


def test_streaks():
    today = date(2026, 3, 10)
    days = {today - timedelta(days=n) for n in (1, 2, 3, 7, 8, 9, 10, 11)}
    assert gamification.streaks(days, today) == (3, 5)  # today not yet active: streak survives
    assert gamification.streaks(days, today + timedelta(days=1)) == (0, 5)
    assert gamification.streaks(set(), today) == (0, 0)


def test_public_profile_is_opt_in_and_hides_email(app, user):
    assert user.get("/progress").status_code == 200
    slug = settings_of(app).public_slug
    visitor = app.test_client()
    assert visitor.get(f"/u/{slug}").status_code == 404
    assert user.post("/api/progress/sharing", json={"is_public": True}).status_code == 200
    page = visitor.get(f"/u/{slug}")
    assert page.status_code == 200
    assert b"Asha Verma" in page.data and b"asha@example.com" not in page.data
    assert page.headers["X-Robots-Tag"] == "noindex"


def test_leaderboard_is_opt_in(user, other):
    assert b"Ravi Kumar" not in user.get("/progress").data
    other.post("/api/progress/sharing", json={"on_leaderboard": True})
    assert b"Ravi Kumar" in user.get("/progress").data
    assert user.post("/api/progress/sharing", json={"on_leaderboard": "yes"}).status_code == 422


def test_tracker_lifecycle_and_ownership(app, user, other):
    created = user.post("/api/applications", json={"company": "Acme", "role": "SDE", "deadline": "2030-01-15"})
    assert created.status_code == 201
    url = f"/api/applications/{created.get_json()['id']}"
    assert user.patch(url, json={"stage": "interview"}).get_json()["stage"] == "interview"
    assert user.patch(url, json={"stage": "nonsense"}).status_code == 422
    assert user.patch(url, json={"stage": ["offer"]}).status_code == 422
    assert other.patch(url, json={"stage": "offer"}).status_code == 404
    assert other.delete(url).status_code == 404
    assert b"Acme" in user.get("/applications").data
    assert b"Acme" not in other.get("/applications").data
    assert user.delete(url).status_code == 200


@pytest.mark.parametrize("body", [
    {"company": "", "role": "SDE"},
    {"company": "Acme", "role": "SDE", "link": "javascript:alert(1)"},
    {"company": "Acme", "role": "SDE", "deadline": "soon"},
])
def test_tracker_validation(user, body):
    assert user.post("/api/applications", json=body).status_code == 422


def test_studio_builtin_generators(app, user, other):
    upload_resume(user)
    letter = user.post("/api/studio/cover_letter",
                       json={"company": "Acme", "role": "Backend Intern", "job_description": JOB_DESCRIPTION})
    assert letter.status_code == 201
    assert user.post("/api/studio/bullets", json={"bullets": "Responsible for the college website"}).status_code == 201
    assert user.post("/api/studio/roadmap", json={"weeks": "4"}).status_code == 201
    assert user.post("/api/studio/roadmap", json={"weeks": 5}).status_code == 422
    assert user.post("/api/studio/unknown", json={}).status_code == 404
    with app.app_context():
        docs = {d.kind: d for d in CareerDocument.query.all()}
        assert "Acme" in docs["cover_letter"].content and "Python" in docs["cover_letter"].content
        assert "[measurable result]" in docs["bullets"].content  # unknown figures are never invented
        assert "Week 4" in docs["roadmap"].content
        first = docs["cover_letter"].id
    assert user.get(f"/studio?id={first}").status_code == 200
    assert other.get(f"/studio?id={first}").status_code == 404


def test_officer_dashboard_is_restricted(app, user, other):
    assert user.get("/officer").status_code == 403
    assert user.get("/officer/export.csv").status_code == 403
    assert app.test_client().get("/officer").status_code == 302
    result = app.test_cli_runner().invoke(args=["make-officer", "asha@example.com"])
    assert result.exit_code == 0
    page = user.get("/officer")
    assert page.status_code == 200 and b"Ravi Kumar" in page.data
    assert "Ravi Kumar" in user.get("/officer/export.csv").get_data(as_text=True)


def test_officer_csv_neutralises_formulas(app, user):
    register(app.test_client(), email="eve@example.com", name="=HYPERLINK(1)")
    app.test_cli_runner().invoke(args=["make-officer", "asha@example.com"])
    assert "'=HYPERLINK(1)" in user.get("/officer/export.csv").get_data(as_text=True)


@pytest.mark.parametrize("registered_password, granted", [(None, True), ("Squatter123", False)])
def test_officer_bootstrap_cannot_be_squatted(tmp_path, registered_password, granted):
    class Config(TestConfig):
        SQLALCHEMY_DATABASE_URI = f"sqlite:///{(tmp_path / 'o.db').as_posix()}"
        UPLOAD_FOLDER = str(tmp_path / "uploads")

    first = create_app(Config)
    if registered_password:
        with first.app_context():
            account = User(name="Someone", email="tpo@example.com")
            account.set_password(registered_password)
            db.session.add(account)
            db.session.commit()

    class WithOfficer(Config):
        OFFICER_EMAIL, OFFICER_PASSWORD = "tpo@example.com", PASSWORD

    with create_app(WithOfficer).app_context():
        row = UserSettings.query.join(User, User.id == UserSettings.user_id).filter(
            User.email == "tpo@example.com").first()
        assert bool(row and row.is_officer) is granted
        db.session.remove()
        db.engine.dispose()


def test_rate_limit_blocks_repeated_logins(app, client):
    app.config["RATELIMIT_ENABLED"] = True
    ratelimit.reset()
    codes = [client.post("/login", data={"email": "a@b.co", "password": "x"}).status_code for _ in range(11)]
    ratelimit.reset()
    assert codes[:10] == [401] * 10 and codes[10] == 429
    assert client.get("/login").status_code == 200


def test_security_headers(client):
    headers = client.get("/").headers
    assert headers["X-Frame-Options"] == "DENY"
    assert headers["X-Content-Type-Options"] == "nosniff"


def test_judge0_without_url_never_runs_code_locally(app):
    with app.app_context():
        app.config.update(CODE_RUNNER="judge0", JUDGE0_URL="")
        assert code_runner.mode() == "disabled"
        app.config["CODE_RUNNER"] = "typo"
        assert code_runner.mode() == "disabled"


def test_hosted_postgres_urls_get_a_driver(monkeypatch):
    for url in ("postgres://u:p@host/db", "postgresql://u:p@host/db"):
        monkeypatch.setenv("DATABASE_URL", url)
        assert _database_url() == "postgresql+psycopg://u:p@host/db"


def test_judge0_submits_then_polls(app, monkeypatch):
    replies = [{"token": "abc"}, {"status": {"id": 1}}, {"status": {"id": 3}, "stdout": "5\n", "time": "0.01"}]
    paths = []

    def fake(path, body=None):
        paths.append(path)
        return replies.pop(0)

    monkeypatch.setattr(code_runner, "_judge0_call", fake)
    monkeypatch.setattr(code_runner, "JUDGE0_POLL_SECONDS", 0)
    with app.app_context():
        app.config.update(CODE_RUNNER="judge0", JUDGE0_URL="https://judge.invalid")
        result = code_runner.run("python", "print(5)")
    assert result["status"] == "ok" and result["stdout"] == "5\n"
    assert "wait=false" in paths[0] and "abc" in paths[1]


@pytest.mark.parametrize("failures, expected", [(1, "hello"), (2, None)])
def test_gemini_retries_one_overload(app, monkeypatch, failures, expected):
    calls = []

    def fake(request, timeout):
        calls.append(1)
        if len(calls) <= failures:
            raise urllib.error.HTTPError(request.full_url, 503, "busy", None, None)
        return io.BytesIO(b'{"candidates": [{"content": {"parts": [{"text": "hello"}]}}]}')

    monkeypatch.setattr(llm.urllib.request, "urlopen", fake)
    monkeypatch.setattr(llm, "RETRY_SECONDS", 0)
    with app.app_context():
        app.config["GEMINI_API_KEY"] = "test-key"
        assert llm.generate("hi") == expected
    assert len(calls) == 2
