"""Shared fixtures. Every test gets a fresh in-memory database with the question banks seeded."""
import io

import pytest

from app import create_app
from app.extensions import db
from config import TestConfig

PASSWORD = "Passw0rd123"

RESUME_LINES = [
    "Asha Verma",
    "asha.verma@example.com | +91 98765 43210 | linkedin.com/in/ashaverma | github.com/ashaverma",
    "Summary",
    "Final-year computer science student focused on backend development.",
    "Education",
    "B.Tech in Computer Science, 2023 - 2027, CGPA 8.6",
    "Technical Skills",
    "Python, Flask, SQL, MySQL, JavaScript, HTML, CSS, Git, REST API, Data Structures",
    "Projects",
    "Placement Portal - Built a Flask and MySQL web app used by 300 students.",
    "Reduced page load time by 40% by optimizing SQL queries and adding caching.",
    "Experience",
    "Software Intern, Acme Labs - Developed 12 REST API endpoints in Python.",
    "Automated regression tests, which improved release confidence for a team of 5.",
    "Achievements",
    "Won first place among 60 teams at the college hackathon.",
]

JOB_DESCRIPTION = (
    "We are hiring a Software Engineer Intern. You will build backend services in Python and Flask, "
    "write SQL queries, and ship features with Git. Experience with Docker, AWS and React is a plus."
)

LONG_ANSWER = (
    "In my final-year project I led a team of 4 to build a placement portal. First, I designed the database "
    "schema, then I implemented the REST API in Python and Flask. For example, I reduced the response time "
    "by 40% by adding an index. As a result, 300 students used it, and I learned to communicate trade-offs."
)


def make_pdf(lines: list[str]) -> bytes:
    """Build a minimal single-page, text-based PDF without any third-party writer."""
    escaped = [line.replace("\\", r"\\").replace("(", r"\(").replace(")", r"\)") for line in lines]
    stream = ("BT /F1 10 Tf 40 780 Td 14 TL\n" + "".join(f"({line}) Tj T*\n" for line in escaped) + "ET").encode("latin-1")
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R "
        b"/Resources << /Font << /F1 5 0 R >> >> >>",
        b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    out, offsets = io.BytesIO(), []
    out.write(b"%PDF-1.4\n")
    for number, body in enumerate(objects, start=1):
        offsets.append(out.tell())
        out.write(str(number).encode() + b" 0 obj\n" + body + b"\nendobj\n")
    xref = out.tell()
    out.write(f"xref\n0 {len(objects) + 1}\n".encode() + b"0000000000 65535 f \n")
    for offset in offsets:
        out.write(f"{offset:010d} 00000 n \n".encode())
    out.write(f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode())
    return out.getvalue()


@pytest.fixture()
def app(tmp_path):
    class Config(TestConfig):
        UPLOAD_FOLDER = str(tmp_path / "uploads")

    application = create_app(Config)
    yield application
    with application.app_context():
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def client(app):
    return app.test_client()


def register(client, email="asha@example.com", name="Asha Verma"):
    return client.post("/register", data={
        "name": name, "email": email, "password": PASSWORD, "confirm_password": PASSWORD,
    })


@pytest.fixture()
def user(client):
    """A client that is registered and signed in."""
    assert register(client).status_code == 302
    return client


@pytest.fixture()
def other(app):
    """A second signed-in student, used for ownership checks."""
    second = app.test_client()
    assert register(second, email="ravi@example.com", name="Ravi Kumar").status_code == 302
    return second


def upload_resume(client, lines=None):
    data = {"resume": (io.BytesIO(make_pdf(lines or RESUME_LINES)), "resume.pdf")}
    return client.post("/api/resume", data=data, content_type="multipart/form-data")
