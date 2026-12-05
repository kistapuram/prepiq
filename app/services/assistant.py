"""Personalized AI Placement Assistant: answers using the student's real scores and profile."""
from ..models import ChatMessage, Resume
from . import llm, readiness_engine

HISTORY_TURNS = 10
MAX_MESSAGE_CHARS = 1500

SUGGESTED_PROMPTS = [
    "What should I focus on this week?",
    "How is my readiness score calculated?",
    "How can I improve my resume?",
    "Give me a 7-day preparation plan",
]

MODULE_ADVICE = {
    "aptitude": "Take one timed mixed test daily and review every explanation you got wrong; speed comes from recognising question patterns.",
    "coding": "Solve two problems a day, easy to medium, and re-solve failed ones the next day without looking at your old code.",
    "resume": "Upload your latest resume, then fix the top three suggestions: quantified bullets and named skills move the score fastest.",
    "interview": "Do one mock interview every two days and answer with the STAR structure, adding one number to every answer.",
    "job_match": "Paste a real job description for your target role and learn the top two missing skills it reports.",
    "cgpa": "Add your CGPA to your profile so the engine can count it; it also decides eligibility cut-offs for most drives.",
    "projects": "Add up to three projects with a tech stack and a measurable outcome; they feed both your resume and interviews.",
    "certifications": "One or two recognised certifications in your target stack are enough; add them to your profile.",
}


def build_context(user) -> dict:
    readiness = readiness_engine.compute(user)
    resume = user.resumes.order_by(Resume.created_at.desc()).first()
    return {"user": user, "readiness": readiness, "resume": resume}


def _context_text(ctx: dict) -> str:
    user, readiness, resume = ctx["user"], ctx["readiness"], ctx["resume"]
    lines = [
        f"Student: {user.name}",
        f"College/branch: {user.college or 'n/a'} / {user.branch or 'n/a'}; graduating {user.graduation_year or 'n/a'}",
        f"Target role: {user.target_role or 'not set'}",
        f"Skills on profile: {', '.join(user.skill_list) or 'none listed'}",
        f"Placement Readiness Score: {readiness['score']}/100 ({readiness['level']})",
        "Module scores (0-100, weight in the readiness score):",
    ]
    for c in readiness["components"]:
        state = f"{c['score']:.0f}" if c["assessed"] else "not attempted"
        lines.append(f"- {c['label']}: {state} (weight {c['weight']}%; {c['basis']})")
    if resume:
        lines.append(f"Latest resume weaknesses: {'; '.join(resume.weaknesses[:3]) or 'none recorded'}")
    return "\n".join(lines)


def _plan(focus: list[dict]) -> str:
    if not focus:
        return "You have maxed out every module. Keep your scores fresh with one test and one mock interview a week."
    days = []
    for day in range(1, 8):
        component = focus[(day - 1) % len(focus)]
        days.append(f"Day {day}: {component['label']} - {MODULE_ADVICE[component['key']].split(';')[0].rstrip('.')}.")
    return "\n".join(days)


def _builtin_reply(message: str, ctx: dict) -> str:
    user, readiness, resume = ctx["user"], ctx["readiness"], ctx["resume"]
    text = message.lower()
    focus = readiness["focus"]
    by_key = {c["key"]: c for c in readiness["components"]}

    def has(*words):
        return any(w in text for w in words)

    def module_line(key):
        c = by_key[key]
        state = f"{c['score']:.0f}/100" if c["assessed"] else "not attempted yet"
        return f"Your {c['label'].lower()} score is {state} ({c['basis'].lower()}). {MODULE_ADVICE[key]}"

    if has("plan", "schedule", "roadmap", "7-day", "7 day", "week"):
        intro = f"Here is a 7-day plan built around your biggest gaps (current readiness {readiness['score']:.0f}/100):"
        return intro + "\n\n" + _plan(focus)

    if has("calculated", "calculate", "formula", "how is my", "weights", "how does the score"):
        parts = "\n".join(f"- {c['label']}: {c['score']:.0f} x {c['weight']}% = {c['contribution']:.1f}" for c in readiness["components"])
        return ("Your Placement Readiness Score is a weighted sum of eight components, each normalised to 0-100. "
                "Modules you have not attempted count as 0.\n\n" + parts +
                f"\n\nTotal: {readiness['score']:.1f}/100 ({readiness['level']}).")

    if has("resume", "cv", "ats"):
        if not resume:
            return "You have not uploaded a resume yet. Upload a PDF on the Resume Analysis page and I will use its score, strengths and weaknesses to guide you."
        tips = "\n".join(f"- {s}" for s in resume.suggestions[:4])
        return f"Your latest resume scored {resume.score}/100. The changes that will raise it most:\n\n{tips}"

    if has("interview", "hr round", "behavioural", "behavioral"):
        return module_line("interview")
    if has("coding", "code", "dsa", "leetcode", "programming", "algorithm"):
        return module_line("coding")
    if has("aptitude", "quant", "logical", "verbal", "reasoning"):
        return module_line("aptitude")
    if has("job", "match", "skill gap", "missing skill", "jd"):
        return module_line("job_match")
    if has("cgpa", "gpa", "marks"):
        return module_line("cgpa")
    if has("project"):
        return module_line("projects")
    if has("certif"):
        return module_line("certifications")

    if has("score", "readiness", "ready", "where do i stand", "progress", "how am i"):
        strongest = max((c for c in readiness["components"] if c["assessed"]), key=lambda c: c["score"], default=None)
        reply = f"Your Placement Readiness Score is {readiness['score']:.0f}/100 - {readiness['level']}. {readiness['description']}"
        if strongest:
            reply += f" Your strongest area is {strongest['label'].lower()} ({strongest['score']:.0f}/100)."
        if focus:
            reply += f" The biggest gain available is {focus[0]['label'].lower()}: up to +{focus[0]['max_gain']:.0f} points."
        return reply

    if has("hello", "hi ", "hey", "thanks", "thank you") or text.strip() in {"hi", "hey"}:
        return (f"Hi {user.first_name}! I can explain your readiness score, build a study plan, or advise on your "
                "resume, coding, aptitude and interviews. What would you like to work on?")

    # Default (also covers "focus", "improve", "weak"): the highest-leverage next steps.
    if not focus:
        return "Every module is at full score. Maintain it with one timed test and one mock interview each week."
    def state(c):
        return f"{c['score']:.0f}/100" if c["assessed"] else "not attempted"

    steps = "\n".join(
        f"{i}. {c['label']} ({state(c)}, up to +{c['max_gain']:.0f} points): {MODULE_ADVICE[c['key']]}"
        for i, c in enumerate(focus, start=1)
    )
    return (f"Your readiness is {readiness['score']:.0f}/100 ({readiness['level']}). "
            f"These are your highest-impact next steps:\n\n{steps}")


def reply(user, message: str) -> tuple[str, str]:
    """Return (reply text, engine label) for the student's message."""
    ctx = build_context(user)
    if llm.is_enabled():
        history = user.chat_messages.order_by(ChatMessage.id.desc()).limit(HISTORY_TURNS).all()
        messages = [{"role": m.role, "content": m.content} for m in reversed(history)]
        messages.append({"role": "user", "content": message})
        system = (
            "You are PrepIQ, a personal campus-placement advisor. Use the student's real data below; never "
            "invent scores. Be specific, encouraging and concise (under 180 words). Use plain text with short "
            "lines or numbered steps, no markdown symbols.\n\nSTUDENT DATA\n" + _context_text(ctx)
        )
        answer = llm.chat(messages, system=system)
        if answer:
            return answer, llm.engine_label()
    return _builtin_reply(message, ctx), llm.BUILTIN_ENGINE
