"""Career Studio: cover letters, resume bullet rewrites and study roadmaps.

Each generator uses Gemini when configured and otherwise a built-in template.
Neither path is meant to invent achievements: unknown facts stay as [bracketed] placeholders.
"""
import re

from . import llm, readiness_engine
from .assistant import MODULE_ADVICE
from .skills import extract_skills

_NO_INVENTION = (
    "Never invent experience, employers, numbers or skills that are not in the input. Where a figure would help "
    "but is unknown, write a placeholder in square brackets such as [number of users]. Reply in plain text "
    "without markdown symbols."
)

WEAK_OPENERS = re.compile(
    r"^(i\s+)?(was\s+)?(responsible for|worked on|helped( with| in)?|involved in|did|made|handled|participated in|"
    r"assisted( with| in)?)\s+", re.IGNORECASE)


def _ask(prompt: str, system: str) -> str | None:
    text = llm.generate(prompt, system=f"{system} {_NO_INVENTION}")
    return text[:8000] if text else None


def cover_letter(user, company: str, role: str, job_description: str, resume_text: str) -> tuple[str, str]:
    answer = _ask(
        f"Write a cover letter of at most 250 words for the {role} role at {company}.\n\n"
        f"CANDIDATE: {user.name}, {user.branch} at {user.college}\nSKILLS: {', '.join(user.skill_list)}\n"
        f"RESUME:\n{resume_text[:8000]}\n\nJOB DESCRIPTION:\n{job_description[:6000]}",
        "You write concise, specific cover letters for campus candidates.",
    )
    if answer:
        return answer, llm.engine_label()

    have = set(extract_skills(resume_text)) | set(user.skill_list)
    matched = [s for s in extract_skills(job_description) if s in have][:5]
    skills = ", ".join(matched or user.skill_list[:5]) or "[your strongest skills]"
    projects = user.projects.limit(2).all()
    if projects:
        evidence = " ".join(
            f"My project {p.title}" + (f" ({p.tech_stack})" if p.tech_stack else "") +
            f": {p.description.rstrip('.') or '[what you built and the result]'}." for p in projects)
    else:
        evidence = "In [project name], I [what you built], which resulted in [measurable outcome]."
    study = " ".join(x for x in (user.branch and f"studying {user.branch}",
                                 user.college and f"at {user.college}") if x) or "[your degree and college]"
    return (
        f"Dear Hiring Team at {company},\n\n"
        f"I am applying for the {role} role. I am {study}, and I bring experience with {skills}.\n\n"
        f"{evidence}\n\n"
        f"What draws me to {company} is [one specific thing about the company or team]. I would welcome the "
        f"chance to discuss how I can contribute.\n\nSincerely,\n{user.name}"
    ), llm.BUILTIN_ENGINE


def improve_bullets(bullets: str, role: str) -> tuple[str, str]:
    answer = _ask(
        f"Rewrite each resume bullet for a {role or 'fresher software engineer'} application. Start with a strong "
        f"action verb, name the technology and the outcome. Return one rewritten bullet per line.\n\n{bullets}",
        "You are an expert resume editor.",
    )
    if answer:
        return answer, llm.engine_label()

    lines = []
    for raw in bullets.splitlines():
        text = raw.strip().lstrip("-*•● ").rstrip(".")
        if not text:
            continue
        stripped = WEAK_OPENERS.sub("", text)
        if stripped != text:
            text = f"Contributed to {stripped}"
        elif text.lower().startswith("i "):
            text = text[2:]
        text = text[:1].upper() + text[1:]
        if not re.search(r"\d", text):
            text += ", achieving [measurable result]"
        if not extract_skills(text):
            text += " using [technologies]"
        lines.append(f"- {text}.")
    return "\n".join(lines), llm.BUILTIN_ENGINE


def roadmap(user, weeks: int) -> tuple[str, str]:
    readiness = readiness_engine.compute(user)
    gaps = sorted(readiness["components"], key=lambda c: c["max_gain"], reverse=True)
    gaps = [c for c in gaps if c["max_gain"] > 0]
    scores = "\n".join(f"- {c['label']}: {c['score']:.0f}/100, weight {c['weight']}%" for c in readiness["components"])
    answer = _ask(
        f"Build a {weeks}-week placement preparation roadmap for a student targeting "
        f"{user.target_role or 'a software role'}. Current readiness {readiness['score']}/100.\n{scores}\n"
        "For each week give a focus line and 3-4 concrete tasks.",
        "You are a placement preparation coach.",
    )
    if answer:
        return answer, llm.engine_label()
    if not gaps:
        return "Every module is at full score. Keep one test and one mock interview each week.", llm.BUILTIN_ENGINE

    blocks = []
    for week in range(1, weeks + 1):
        first = gaps[(2 * (week - 1)) % len(gaps)]
        tasks = [f"- {MODULE_ADVICE[first['key']]}"]
        focus = first["label"]
        if len(gaps) > 1:
            second = gaps[(2 * week - 1) % len(gaps)]
            focus = f"{first['label']} and {second['label']}"
            tasks.append(f"- {MODULE_ADVICE[second['key']]}")
        tasks.append("- Finish the week with one mixed aptitude test and review your readiness trend.")
        blocks.append(f"Week {week}: {focus}\n" + "\n".join(tasks))
    return "\n\n".join(blocks), llm.BUILTIN_ENGINE
