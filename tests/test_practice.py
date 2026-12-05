"""Features 3, 4 and 7: aptitude tests, coding practice and the mock interview."""
import pytest

from app.models import AptitudeAttempt, CodingProblem, InterviewSession
from app.seeds.coding_data import PROBLEMS
from app.services import code_runner

from .conftest import LONG_ANSWER

SUM_SOLUTION = "a, b = map(int, input().split())\nprint(a + b)\n"


# ---- Aptitude ---------------------------------------------------------------

def _start_aptitude(client, app, category="mixed", count=5):
    response = client.post("/aptitude/start", data={"category": category, "count": count})
    assert response.status_code == 302
    attempt_id = int(response.headers["Location"].rsplit("/", 1)[1])
    with app.app_context():
        attempt = app.extensions["sqlalchemy"].session.get(AptitudeAttempt, attempt_id)
        key = {str(a.question_id): a.question.correct_index for a in attempt.answers}
    return attempt_id, key


def test_aptitude_full_marks(user, app):
    attempt_id, key = _start_aptitude(user, app)
    assert len(key) == 5
    assert user.get(f"/aptitude/test/{attempt_id}").status_code == 200

    data = user.post(f"/api/aptitude/{attempt_id}/submit", json={"answers": key}).get_json()
    assert data["score"] == 100
    result = user.get(data["redirect"])
    assert result.status_code == 200 and b"Question review" in result.data
    # A finished attempt cannot be re-graded.
    again = user.post(f"/api/aptitude/{attempt_id}/submit", json={"answers": {}}).get_json()
    assert "score" not in again
    assert user.get(f"/aptitude/test/{attempt_id}").status_code == 302


def test_aptitude_partial_and_invalid_answers(user, app):
    attempt_id, key = _start_aptitude(user, app, "quantitative", 5)
    first, second, *_rest = key
    answers = {first: key[first], second: 99, "not-a-question": 0}
    data = user.post(f"/api/aptitude/{attempt_id}/submit", json={"answers": answers}).get_json()
    assert data["score"] == 20


def test_aptitude_start_validation_and_ownership(user, other, app):
    assert user.post("/aptitude/start", data={"category": "bogus", "count": 5}).headers["Location"].endswith("/aptitude")
    attempt_id, _key = _start_aptitude(user, app)
    # Starting again resumes the running test instead of creating a second one.
    assert user.post("/aptitude/start", data={"category": "mixed", "count": 5}).headers["Location"].endswith(
        f"/aptitude/test/{attempt_id}")
    assert other.get(f"/aptitude/test/{attempt_id}").status_code == 404
    assert other.post(f"/api/aptitude/{attempt_id}/submit", json={"answers": {}}).status_code == 404
    assert other.delete(f"/api/aptitude/{attempt_id}").status_code == 404
    assert user.delete(f"/api/aptitude/{attempt_id}").status_code == 200


# ---- Coding -----------------------------------------------------------------

def test_coding_run_and_submit(user):
    assert user.get("/coding/sum-of-two-numbers").status_code == 200
    assert user.get("/coding/no-such-problem").status_code == 404

    run = user.post("/api/coding/sum-of-two-numbers/run", json={"language": "python", "code": SUM_SOLUTION}).get_json()
    assert run["result"]["status"] == "accepted" and run["result"]["total"] == 2  # samples only

    data = user.post("/api/coding/sum-of-two-numbers/submit", json={"language": "python", "code": SUM_SOLUTION}).get_json()
    assert data["result"]["status"] == "accepted" and data["first_solve"] is True
    hidden = [r for r in data["result"]["results"] if r["hidden"]]
    assert hidden and all("input" not in r and "expected" not in r for r in hidden)

    again = user.post("/api/coding/sum-of-two-numbers/submit", json={"language": "python", "code": SUM_SOLUTION}).get_json()
    assert again["first_solve"] is False
    assert user.get("/coding?status=solved").status_code == 200


def test_coding_failure_verdicts(user, app):
    def submit(code):
        return user.post("/api/coding/sum-of-two-numbers/submit", json={"language": "python", "code": code}).get_json()

    assert submit("print(0)")["result"]["status"] == "wrong_answer"
    assert submit("raise SystemExit(3)")["result"]["status"] == "runtime_error"
    app.config["CODE_TIMEOUT_SECONDS"] = 1
    timed_out = submit("while True:\n    pass\n")["result"]
    assert timed_out["status"] == "timeout" and len(timed_out["results"]) == 1  # stops at the first timeout

    assert user.post("/api/coding/sum-of-two-numbers/run", json={"language": "cobol", "code": "x"}).status_code == 422
    assert user.post("/api/coding/sum-of-two-numbers/run", json={"language": "python", "code": "  "}).status_code == 422


def test_coding_disabled_runner(user, app):
    app.config["CODE_RUNNER"] = "disabled"
    assert b"Code execution is disabled" in user.get("/coding/sum-of-two-numbers").data
    response = user.post("/api/coding/sum-of-two-numbers/run", json={"language": "python", "code": SUM_SOLUTION})
    assert response.status_code in (422, 503)


@pytest.mark.parametrize("problem", PROBLEMS, ids=lambda p: p["slug"])
def test_reference_solutions_pass_their_test_cases(app, problem):
    """Guards the problem bank: every stored test case must agree with the reference solution."""
    with app.app_context():
        stored = CodingProblem.query.filter_by(slug=problem["slug"]).one()
        assert stored.samples, "each problem needs at least one visible sample"
        outcome = code_runner.judge("python", problem["solution"], stored.test_cases, reveal_all=True)
    assert outcome["status"] == "accepted", outcome["results"]


# ---- Mock interview ---------------------------------------------------------

def _start_interview(client, category="mixed"):
    response = client.post("/interview/start", data={"category": category, "role": "Backend Engineer"})
    assert response.status_code == 302
    return int(response.headers["Location"].rsplit("/", 1)[1])


def test_interview_full_flow(user, app):
    session_id = _start_interview(user)
    page = user.get(f"/interview/session/{session_id}")
    assert page.status_code == 200 and b"interview-state" in page.data
    assert user.get(f"/interview/result/{session_id}").status_code == 302  # not finished yet

    short = user.post(f"/api/interview/{session_id}/answer", json={"answer": "too short"})
    assert short.status_code == 422 and "answer" in short.get_json()["fields"]

    for position in range(1, 6):
        data = user.post(f"/api/interview/{session_id}/answer", json={"answer": LONG_ANSWER}).get_json()
        evaluation = data["evaluation"]
        assert evaluation["position"] == position and 0 <= evaluation["score"] <= 100
        assert all(0 <= evaluation[d] <= 10 for d in ("clarity", "relevance", "specificity"))
        assert evaluation["tips"] and evaluation["feedback"]
        if position < 5:
            assert not data["done"] and data["next"]["position"] == position + 1
    assert data["done"] and data["redirect"].endswith(f"/interview/result/{session_id}")

    done = user.post(f"/api/interview/{session_id}/answer", json={"answer": LONG_ANSWER})
    assert done.status_code == 409 and done.get_json()["redirect"]

    result = user.get(f"/interview/result/{session_id}")
    assert result.status_code == 200 and b"Answer review" in result.data
    assert user.get(f"/interview/session/{session_id}").status_code == 302
    with app.app_context():
        stored = app.extensions["sqlalchemy"].session.get(InterviewSession, session_id)
        assert stored.status == "completed" and stored.overall_score > 0 and stored.summary


def test_interview_scoring_rewards_better_answers(user):
    session_id = _start_interview(user, "behavioral")
    weak = user.post(f"/api/interview/{session_id}/answer",
                     json={"answer": "I basically just did some stuff and it kind of worked out I guess."}).get_json()
    strong = user.post(f"/api/interview/{session_id}/answer", json={"answer": LONG_ANSWER}).get_json()
    assert strong["evaluation"]["score"] > weak["evaluation"]["score"]


def test_interview_ownership_and_delete(user, other):
    session_id = _start_interview(user, "hr")
    assert other.get(f"/interview/session/{session_id}").status_code == 404
    assert other.post(f"/api/interview/{session_id}/answer", json={"answer": LONG_ANSWER}).status_code == 404
    assert other.delete(f"/api/interview/{session_id}").status_code == 404
    assert user.post("/interview/start", data={"category": "bogus"}).headers["Location"].endswith("/interview")
    assert user.delete(f"/api/interview/{session_id}").status_code == 200
    assert user.get(f"/interview/session/{session_id}").status_code == 404
