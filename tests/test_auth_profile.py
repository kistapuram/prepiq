"""Features 1-2: registration, login, profile and dashboard."""
from app import create_app
from app.models import User
from config import TestConfig

from .conftest import PASSWORD, register

PAGES = ["/dashboard", "/readiness", "/profile", "/aptitude", "/coding", "/interview", "/resume", "/job-match",
         "/assistant"]


def test_public_pages(client):
    assert client.get("/").status_code == 200
    assert client.get("/login").status_code == 200
    assert client.get("/register").status_code == 200
    assert client.get("/health").get_json() == {"status": "ok"}
    assert client.get("/static/css/app.css").status_code == 200
    assert client.get("/no-such-page").status_code == 404


def test_pages_require_login(client):
    for path in PAGES:
        response = client.get(path)
        assert response.status_code == 302 and "/login" in response.headers["Location"], path
    response = client.post("/api/assistant/message", json={"message": "hi"})
    assert response.status_code == 401 and response.get_json()["ok"] is False


def test_every_page_renders_for_a_new_student(user):
    for path in PAGES:
        assert user.get(path).status_code == 200, path


def test_register_validation(client, app):
    response = client.post("/register", data={"name": "A", "email": "nope", "password": "short",
                                              "confirm_password": "short"})
    assert response.status_code == 422
    assert register(client).status_code == 302
    client.post("/logout")
    duplicate = register(client)
    assert duplicate.status_code == 422 and b"already exists" in duplicate.data
    with app.app_context():
        assert User.query.count() == 1
        assert User.query.first().password_hash != PASSWORD


def test_login_logout_and_safe_redirect(user):
    user.post("/logout")
    assert user.get("/dashboard").status_code == 302

    wrong = user.post("/login", data={"email": "asha@example.com", "password": "wrong-password1"})
    assert wrong.status_code == 401

    hostile = user.post("/login?next=//evil.example.com", data={"email": "asha@example.com", "password": PASSWORD})
    assert hostile.headers["Location"].endswith("/dashboard")
    user.post("/logout")
    local = user.post("/login?next=/coding", data={"email": "asha@example.com", "password": PASSWORD})
    assert local.headers["Location"].endswith("/coding")


def test_csrf_is_enforced_outside_tests():
    class Config(TestConfig):
        WTF_CSRF_ENABLED = True

    client = create_app(Config).test_client()
    assert client.post("/login", data={"email": "a@b.co", "password": PASSWORD}).status_code == 400


def test_profile_update_and_validation(user, app):
    payload = {"name": "Asha Verma", "college": "ABC Institute", "branch": "CSE", "target_role": "SDE",
               "skills": "python, Python, sql", "cgpa": "8.5", "graduation_year": "", "bio": "",
               "linkedin": "https://linkedin.com/in/asha", "github": ""}
    data = user.put("/api/profile", json=payload).get_json()
    assert data["ok"] and len(data["skills"]) == 2  # de-duplicated
    assert data["readiness"] == 8.5  # CGPA 8.5 -> 85/100 at a 10% weight

    bad = user.put("/api/profile", json={**payload, "cgpa": "11"})
    assert bad.status_code == 422 and "cgpa" in bad.get_json()["fields"]
    bad = user.put("/api/profile", json={**payload, "linkedin": "javascript:alert(1)"})
    assert bad.status_code == 422 and "linkedin" in bad.get_json()["fields"]


def test_projects_and_certifications_crud(user, other):
    created = user.post("/api/projects", json={"title": "Portal", "tech_stack": "Flask", "description": "", "link": ""})
    assert created.status_code == 201
    project_id = created.get_json()["project"]["id"]
    assert user.post("/api/projects", json={"title": ""}).status_code == 422

    assert other.put(f"/api/projects/{project_id}", json={"title": "Stolen"}).status_code == 404
    assert other.delete(f"/api/projects/{project_id}").status_code == 404

    updated = user.put(f"/api/projects/{project_id}", json={"title": "Placement Portal"}).get_json()
    assert updated["project"]["title"] == "Placement Portal"

    cert = user.post("/api/certifications", json={"name": "AWS Cloud Practitioner", "issuer": "AWS", "year": 2025})
    assert cert.status_code == 201
    assert user.delete(f"/api/certifications/{cert.get_json()['certification']['id']}").status_code == 200
    assert user.delete(f"/api/projects/{project_id}").status_code == 200


def test_change_password_and_delete_account(user, app):
    wrong = user.patch("/api/profile/password", json={"current_password": "nope", "new_password": "NewPassw0rd",
                                                      "confirm_password": "NewPassw0rd"})
    assert wrong.status_code == 422
    changed = user.patch("/api/profile/password", json={"current_password": PASSWORD, "new_password": "NewPassw0rd",
                                                        "confirm_password": "NewPassw0rd"})
    assert changed.status_code == 200

    assert user.delete("/api/profile", json={"password": PASSWORD}).status_code == 422
    assert user.delete("/api/profile", json={"password": "NewPassw0rd"}).status_code == 200
    with app.app_context():
        assert User.query.count() == 0
    assert user.get("/dashboard").status_code == 302
