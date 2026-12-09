# PrepIQ

[![live demo](https://img.shields.io/badge/live%20demo-online-2ea44f?style=flat-square)](https://prepiq-ayny.onrender.com) ![python](https://img.shields.io/badge/python-3.12-3776AB?style=flat-square&logo=python&logoColor=white) ![flask](https://img.shields.io/badge/flask-web%20app-000000?style=flat-square&logo=flask&logoColor=white) ![postgresql](https://img.shields.io/badge/postgresql-ready-4169E1?style=flat-square&logo=postgresql&logoColor=white) ![gemini](https://img.shields.io/badge/gemini-AI-4285F4?style=flat-square&logo=googlegemini&logoColor=white)

**Live demo:** <https://prepiq-ayny.onrender.com>

*Hosted on a free plan: the first visit after a quiet spell can take up to a minute.*

An AI-powered, centralized platform for campus placement preparation. Students practise aptitude,
coding and interviews, get their resume analysed and matched against job descriptions, and see
everything consolidated into one Placement Readiness Score.

## Screenshots

<p align="center"><a href="https://prepiq-ayny.onrender.com"><img src="docs/screenshots/01-home.png" alt="PrepIQ landing page" width="880"></a></p>

<table>
<tr><td width="50%" valign="top"><a href="docs/screenshots/02-dashboard.png"><img src="docs/screenshots/02-dashboard.png" alt="Dashboard"></a><br><sub><b>Dashboard</b>. One readiness score, the factors behind it and the next best steps.</sub></td><td width="50%" valign="top"><a href="docs/screenshots/03-readiness.png"><img src="docs/screenshots/03-readiness.png" alt="Readiness score"></a><br><sub><b>Readiness score</b>. Every point is explained, with the score over time.</sub></td></tr>
<tr><td width="50%" valign="top"><a href="docs/screenshots/05-resume.png"><img src="docs/screenshots/05-resume.png" alt="Resume analysis"></a><br><sub><b>Resume analysis</b>. Score, detected skills, strengths and specific fixes.</sub></td><td></td></tr>
</table>

<sub>Screenshots use the built-in demo account, which comes with sample data.</sub>

## Features

| # | Feature | Where |
|---|---------|-------|
| 1 | Student registration & login | `/register`, `/login` |
| 2 | Student profile & dashboard | `/profile`, `/dashboard` |
| 3 | Aptitude practice (timed tests, server-side grading, explanations) | `/aptitude` |
| 4 | Coding practice (in-browser editor, run samples, judged submissions) | `/coding` |
| 5 | Resume analysis (PDF upload, score, skills, strengths, weaknesses, suggestions) | `/resume` |
| 6 | Resume-to-job matching (match %, matching/missing skills, skill-gap advice) | `/job-match` |
| 7 | AI mock interview (scored on clarity, relevance, specificity) | `/interview` |
| 8 | Placement Readiness Score (weighted, fully explained, trend over time) | `/readiness` |
| 9 | Personalized AI placement assistant (answers from the student's real data) | `/assistant` |
| 10 | One-click demo account with sample data (private per visitor, expires after 24 h) | `/` |
| 11 | XP, levels, streaks, badges, activity heatmap and opt-in leaderboard | `/progress` |
| 12 | Shareable public profile (opt-in, email never shown) | `/u/<slug>` |
| 13 | Career Studio: cover letters, resume bullet rewrites, study roadmaps | `/studio` |
| 14 | Job application tracker (drag-and-drop board, deadlines) | `/applications` |
| 15 | Voice interview mode: question read-aloud, dictation, speaking pace and filler words | `/interview` |
| 16 | Placement officer dashboard: cohort analytics and CSV export (role-based access) | `/officer` |

## Architecture

```mermaid
flowchart LR
  B[Browser: Jinja pages + JS modules + Web Speech] -->|HTTPS, CSRF| F[Flask blueprints]
  F --> S[Services: analyzers, readiness engine, gamification]
  S --> DB[(SQLite / PostgreSQL)]
  S -.optional.-> G[Gemini API]
  S -.-> J[Judge0 code execution]
```

## Quick start

Requires Python 3.10+.

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows  (macOS/Linux: source .venv/bin/activate)
pip install -r requirements.txt
python run.py
```

Open <http://127.0.0.1:5000> and register an account. On first run the app creates the SQLite
database in `instance/` and seeds the aptitude, coding and interview question banks.

No configuration is required. To change anything, copy `.env.example` to `.env`.

## AI engine

Every AI feature (resume analysis, job matching, interview evaluation, assistant) has two engines
that return the same result shape:

- **Built-in analyzer** (default): deterministic, rule-based, works offline.
- **Google Gemini**: used when `GEMINI_API_KEY` is set in `.env`. If a request fails or returns
  invalid output, that request falls back to the built-in analyzer.

Each result shows which engine produced it.

## Readiness score

`score = Σ (component score × weight) / 100`, each component normalised to 0–100. A component the
student has not attempted contributes 0. Weights live in `config.py` (`READINESS_WEIGHTS`):

| Aptitude | Coding | Resume | Interview | Job match | CGPA | Projects | Certifications |
|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|
| 20 | 20 | 15 | 15 | 10 | 10 | 5 | 5 |

## Code execution — security note

`CODE_RUNNER=local` runs each submission in a separate process with a hard timeout, an isolated
interpreter, a throw-away working directory and a stripped environment. That limits accidents; it
is **not** a security sandbox: submitted code runs with the server's OS permissions and can read
files or open network connections. Use it on your own machine or a trusted lab network only.

Before exposing PrepIQ publicly, set `CODE_RUNNER=judge0` with a `JUDGE0_URL` (Judge0 runs code in
isolated containers), or `CODE_RUNNER=disabled`. JavaScript is offered locally only when `node` is
on the PATH.

## Tests

```bash
python -m pytest tests
```

The suite uses an in-memory database and covers all nine features, ownership checks between
students, and verifies every coding problem's test cases against its reference solution.

## Styling

The compiled stylesheet `app/static/css/app.css` is included, so Node is not needed to run the
app. After changing templates, JS class names or `app/static/css/src/app.css`, rebuild it:

```bash
npm install
npm run build:css
```

## Project layout

```
config.py            configuration (reads .env)
run.py               development entry point
app/
  __init__.py        application factory, error handlers, CLI (flask seed, flask init-db)
  models/            SQLAlchemy models
  routes/            one blueprint per feature (pages + JSON API)
  services/          analyzers, readiness engine, code runner, Gemini client
  seeds/             question banks
  templates/         Jinja layouts, components and pages
  static/            CSS, JS modules, vendored libraries
tests/               pytest suite
```

## Deploy (Render + Neon, free tiers)

1. Create a PostgreSQL database at <https://neon.tech> and copy its connection string.
2. Create a Gemini API key at <https://aistudio.google.com/apikey> (optional).
3. Push this folder to a GitHub repository.
4. At <https://render.com>: **New + → Blueprint**, select the repository. `render.yaml` configures the
   service; paste `DATABASE_URL`, `GEMINI_API_KEY` and, if wanted, `OFFICER_EMAIL` / `OFFICER_PASSWORD`
   when prompted.
5. Open the service URL and press **Try the live demo**.

Things to know about this setup:

- A free Render service sleeps when idle, so the first request after a pause is slow.
- Its disk is temporary: uploaded PDF files disappear on restart. Analyses and extracted text stay in the database.
- `https://ce.judge0.com` is a shared public instance with no uptime guarantee and its own rate limits.
  Submitted code is sent to it. For dependable use, host Judge0 yourself or use a paid plan.
- With `GEMINI_API_KEY` set, resume text, job descriptions, answers and chat messages are sent to Google.
- Rate limits are held in memory, so run a single instance.

The `Dockerfile` also runs on any container host. `python run.py` is for local development only.
