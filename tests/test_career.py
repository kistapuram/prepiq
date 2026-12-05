"""Features 5, 6, 8 and 9: resume analysis, job matching, readiness score and the AI assistant."""
import io
import os

from app.models import ChatMessage, ReadinessSnapshot, Resume

from .conftest import JOB_DESCRIPTION, RESUME_LINES, upload_resume


# ---- Resume analysis --------------------------------------------------------

def test_resume_upload_and_analysis(user, app):
    response = upload_resume(user)
    assert response.status_code == 201, response.get_json()
    data = response.get_json()
    assert 0 < data["score"] <= 100

    with app.app_context():
        resume = Resume.query.one()
        assert {"Python", "Flask"} <= set(resume.skills)
        assert resume.strengths and resume.suggestions is not None and resume.weaknesses is not None
        assert sum(part["max"] for part in resume.breakdown) == 100
        assert sum(part["score"] for part in resume.breakdown) == resume.score
        assert os.path.exists(os.path.join(app.config["UPLOAD_FOLDER"], resume.stored_name))
        resume_id = resume.id

    page = user.get(data["redirect"])
    assert page.status_code == 200 and b"resume.pdf" in page.data
    assert user.get(f"/resume/{resume_id}/file").data.startswith(b"%PDF-")
    report = user.get(f"/resume/{resume_id}/report")
    assert report.status_code == 200 and "attachment" in report.headers["Content-Disposition"]


def test_resume_rejects_bad_files(user, app):
    def post(content, name):
        return user.post("/api/resume", data={"resume": (io.BytesIO(content), name)}, content_type="multipart/form-data")

    assert user.post("/api/resume", data={}, content_type="multipart/form-data").status_code == 422
    assert post(b"hello", "resume.docx").status_code == 415
    assert post(b"this is not a pdf", "resume.pdf").status_code == 422
    assert post(b"", "resume.pdf").status_code == 422
    assert upload_resume(user, ["Too short"]).status_code == 422  # no readable text
    with app.app_context():
        assert Resume.query.count() == 0
    assert os.listdir(app.config["UPLOAD_FOLDER"]) == []


def test_resume_ownership_and_delete(user, other, app):
    upload_resume(user)
    with app.app_context():
        resume = Resume.query.one()
        resume_id, stored = resume.id, resume.stored_name
    for path in (f"/resume?id={resume_id}", f"/resume/{resume_id}/file", f"/resume/{resume_id}/report"):
        assert other.get(path).status_code == 404
    assert other.delete(f"/api/resume/{resume_id}").status_code == 404

    assert user.delete(f"/api/resume/{resume_id}").status_code == 200
    assert not os.path.exists(os.path.join(app.config["UPLOAD_FOLDER"], stored))


# ---- Job matching -----------------------------------------------------------

def _resume_id(app):
    with app.app_context():
        return Resume.query.one().id


def test_job_match(user, app):
    upload_resume(user)
    response = user.post("/api/job-match", json={"job_title": "SDE Intern", "job_description": JOB_DESCRIPTION,
                                                 "resume_id": _resume_id(app)})
    assert response.status_code == 201
    data = response.get_json()
    assert 0 < data["match_percent"] < 100

    page = user.get(data["redirect"])
    assert page.status_code == 200
    html = page.get_data(as_text=True)
    assert "Matching skills" in html and "Skill-gap recommendations" in html
    assert "Docker" in html  # reported as missing, with advice


def test_job_match_uses_profile_skills(user, app):
    upload_resume(user)
    body = {"job_title": "", "job_description": JOB_DESCRIPTION, "resume_id": _resume_id(app)}
    before = user.post("/api/job-match", json=body).get_json()["match_percent"]
    user.put("/api/profile", json={"name": "Asha Verma", "skills": "Docker, AWS, React"})
    after = user.post("/api/job-match", json=body).get_json()["match_percent"]
    assert after > before


def test_job_match_validation_and_ownership(user, other, app):
    upload_resume(user)
    resume_id = _resume_id(app)
    short = user.post("/api/job-match", json={"job_description": "Too short", "resume_id": resume_id})
    assert short.status_code == 422 and "job_description" in short.get_json()["fields"]
    assert user.post("/api/job-match", json={"job_description": JOB_DESCRIPTION}).status_code == 422
    assert other.post("/api/job-match", json={"job_description": JOB_DESCRIPTION, "resume_id": resume_id}).status_code == 404

    created = user.post("/api/job-match", json={"job_description": JOB_DESCRIPTION, "resume_id": resume_id}).get_json()
    match_id = created["redirect"].rsplit("=", 1)[1]
    assert other.get(f"/job-match?id={match_id}").status_code == 404
    assert other.delete(f"/api/job-match/{match_id}").status_code == 404
    assert user.delete(f"/api/job-match/{match_id}").status_code == 200


# ---- Readiness score --------------------------------------------------------

def test_readiness_weights_sum_to_100(app):
    assert sum(app.config["READINESS_WEIGHTS"].values()) == 100


def test_readiness_reflects_activity(user, app):
    def score():
        return user.post("/api/readiness/refresh").get_json()

    start = score()
    assert start["score"] == 0 and start["level"] == "Not yet assessed"

    resume_score = upload_resume(user).get_json()["score"]
    weight = app.config["READINESS_WEIGHTS"]["resume"]
    assert score()["score"] == round(resume_score * weight / 100, 1)

    user.put("/api/profile", json={"name": "Asha Verma", "cgpa": "9"})
    assert score()["score"] == round(resume_score * weight / 100 + 9.0, 1)
    with app.app_context():
        assert ReadinessSnapshot.query.count() >= 2  # history for the trend chart

    assert user.get("/readiness").status_code == 200
    assert user.get("/dashboard").status_code == 200
    report = user.get("/readiness/report")
    assert report.status_code == 200 and "Placement Readiness Report" in report.get_data(as_text=True)


# ---- AI assistant -----------------------------------------------------------

def test_assistant_replies_with_real_data(user, app):
    def ask(text):
        response = user.post("/api/assistant/message", json={"message": text})
        assert response.status_code == 200
        return response.get_json()["reply"]

    reply = ask("How is my readiness score calculated?")
    assert reply["role"] == "assistant" and reply["engine"] == "Built-in analyzer"
    assert "weighted" in reply["content"] and "Aptitude" in reply["content"]

    assert "not uploaded a resume" in ask("How can I improve my resume?")["content"]
    resume_score = upload_resume(user).get_json()["score"]
    assert f"{resume_score}/100" in ask("How can I improve my resume?")["content"]
    assert "Day 7" in ask("Give me a 7-day preparation plan")["content"]

    assert user.post("/api/assistant/message", json={"message": "   "}).status_code == 422
    page = user.get("/assistant")
    assert page.status_code == 200 and b"7-day preparation plan" in page.data
    with app.app_context():
        assert ChatMessage.query.count() == 8

    assert user.delete("/api/assistant/history").status_code == 200
    with app.app_context():
        assert ChatMessage.query.count() == 0


def test_assistant_history_is_private(user, other, app):
    user.post("/api/assistant/message", json={"message": "What should I focus on this week?"})
    other.delete("/api/assistant/history")
    with app.app_context():
        assert ChatMessage.query.count() == 2
    assert b"What should I focus on this week?" not in other.get("/assistant").data.split(b"chat-data")[1]


def test_user_text_is_escaped(user):
    """Stored chat text is embedded as JSON and must not be able to close the script element."""
    user.post("/api/assistant/message", json={"message": "</script><script>alert(1)</script>"})
    html = user.get("/assistant").get_data(as_text=True)
    assert "<script>alert(1)</script>" not in html
