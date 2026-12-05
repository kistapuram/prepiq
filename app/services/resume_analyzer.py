"""Resume analysis: PDF text extraction, rubric scoring and feedback.

Two engines produce the same result shape:
* Gemini (when GEMINI_API_KEY is set) scores the resume against the rubric below.
* The built-in analyzer applies the same rubric with transparent rules.
"""
import io
import re

from pypdf import PdfReader
from pypdf.errors import PdfReadError

from . import llm
from .skills import extract_skills

MIN_RESUME_CHARS = 200
MAX_PAGES = 10

# (key, label, maximum points) - sums to 100
RUBRIC = [
    ("contact", "Contact & links", 10),
    ("structure", "Structure & sections", 25),
    ("skills", "Skills coverage", 20),
    ("impact", "Impact & action verbs", 25),
    ("depth", "Projects & experience", 10),
    ("readability", "Length & readability", 10),
]

SECTIONS = {
    "Education": r"\b(education|academic (background|qualifications?))\b",
    "Skills": r"\b((technical )?skills|technologies|tech stack)\b",
    "Projects": r"\b(projects?|academic projects?)\b",
    "Experience": r"\b(experience|internships?|employment|work history)\b",
    "Achievements": r"\b(achievements?|awards?|certifications?|accomplishments?|honou?rs)\b",
    "Summary": r"\b(summary|objective|profile|about me)\b",
}

ACTION_VERBS = frozenset(
    """built developed designed implemented created led managed optimized optimised improved reduced increased
    automated deployed integrated analyzed analysed architected delivered launched engineered collaborated
    achieved trained tested migrated refactored researched presented mentored organized organised solved
    streamlined published won secured""".split()
)


class ResumeError(Exception):
    """Raised with a user-facing message when a resume cannot be processed."""


def extract_text(data: bytes) -> str:
    if not data.startswith(b"%PDF-"):
        raise ResumeError("That file is not a valid PDF.")
    try:
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted:
            raise ResumeError("The PDF is password protected. Upload an unlocked copy.")
        if len(reader.pages) > MAX_PAGES:
            raise ResumeError(f"Resumes are limited to {MAX_PAGES} pages.")
        text = "\n".join((page.extract_text() or "") for page in reader.pages)
    except ResumeError:
        raise
    except (PdfReadError, ValueError, KeyError, OSError) as exc:
        raise ResumeError("We could not read that PDF. Export it again and retry.") from exc
    text = re.sub(r"[ \t]+", " ", text).strip()
    if len(text) < MIN_RESUME_CHARS:
        raise ResumeError(
            "No readable text was found. Scanned or image-only resumes are not supported; "
            "upload a text-based PDF."
        )
    return text


def _facts(text: str) -> dict:
    """Observable facts about the resume that drive both scoring and feedback."""
    lower = text.lower()
    words = re.findall(r"[A-Za-z][A-Za-z+#.'-]*", text)
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    bullets = [ln for ln in lines if re.match(r"^[•●▪\-\*–o]\s+", ln) or len(ln.split()) >= 8]
    return {
        "words": len(words),
        "email": bool(re.search(r"[\w.+-]+@[\w-]+\.[\w.]+", text)),
        "phone": bool(re.search(r"(\+?\d[\d\s().-]{8,}\d)", text)),
        "linkedin": "linkedin.com" in lower,
        "github": "github.com" in lower or "gitlab.com" in lower,
        "sections": [name for name, pattern in SECTIONS.items() if re.search(pattern, lower)],
        "skills": extract_skills(text),
        "verbs": sorted({w.lower() for w in words} & ACTION_VERBS),
        "quantified": sum(1 for ln in bullets if re.search(r"\d+\s?(%|x\b|\+|k\b|ms\b|users|hours|days)|\b\d{2,}\b", ln.lower())),
        "bullets": len(bullets),
    }


def _score_rubric(f: dict) -> dict[str, int]:
    contact = 4 * f["email"] + 2 * f["phone"] + 2 * f["linkedin"] + 2 * f["github"]

    core = sum(s in f["sections"] for s in ("Education", "Skills", "Projects", "Experience"))
    extra = sum(s in f["sections"] for s in ("Achievements", "Summary"))
    structure = core * 5 + min(extra, 2) * 2.5

    skills = min(20, len(f["skills"]) * 2)

    verb_points = min(12, len(f["verbs"]) * 1.5)
    quant_points = min(13, f["quantified"] * 3.25)
    impact = verb_points + quant_points

    depth = 5 * ("Projects" in f["sections"]) + 5 * ("Experience" in f["sections"])

    if 300 <= f["words"] <= 800:
        readability = 10
    elif 200 <= f["words"] < 300 or 800 < f["words"] <= 1100:
        readability = 6
    else:
        readability = 3

    raw = {"contact": contact, "structure": structure, "skills": skills, "impact": impact,
           "depth": depth, "readability": readability}
    return {key: int(round(value)) for key, value in raw.items()}


def _feedback(f: dict, scores: dict[str, int]) -> tuple[list[str], list[str], list[str]]:
    strengths, weaknesses, suggestions = [], [], []

    if len(f["skills"]) >= 8:
        strengths.append(f"Broad technical skill set: {len(f['skills'])} recognised skills including {', '.join(f['skills'][:5])}.")
    elif len(f["skills"]) < 5:
        weaknesses.append(f"Only {len(f['skills'])} recognisable technical skills were found.")
        suggestions.append("Add a dedicated Skills section listing languages, frameworks, databases and tools by name.")

    if f["quantified"] >= 3:
        strengths.append(f"{f['quantified']} statements are backed by numbers, which makes impact credible.")
    else:
        weaknesses.append("Few achievements are quantified, so impact is hard to judge.")
        suggestions.append("Rewrite project and internship bullets with measurable results, e.g. \"reduced load time by 40%\" or \"served 500+ users\".")

    if len(f["verbs"]) >= 6:
        strengths.append("Bullets open with strong action verbs such as " + ", ".join(f["verbs"][:4]) + ".")
    else:
        weaknesses.append("Descriptions rely on passive phrasing instead of action verbs.")
        suggestions.append("Start each bullet with an action verb: built, designed, optimized, automated, deployed.")

    missing = [s for s in ("Education", "Skills", "Projects", "Experience") if s not in f["sections"]]
    if not missing:
        strengths.append("All core sections are present: Education, Skills, Projects and Experience.")
    else:
        weaknesses.append("Missing or unlabelled section(s): " + ", ".join(missing) + ".")
        if "Experience" in missing:
            suggestions.append("Add an Experience/Internships section; include hackathons, freelance work or open-source contributions if you have no internship yet.")
        for section in (s for s in missing if s != "Experience"):
            suggestions.append(f"Add a clearly headed {section} section so recruiters and ATS parsers can find it.")

    if scores["contact"] == 10:
        strengths.append("Complete contact block with email, phone, LinkedIn and GitHub.")
    else:
        absent = [label for key, label in (("email", "email"), ("phone", "phone number"),
                                           ("linkedin", "LinkedIn URL"), ("github", "GitHub URL")) if not f[key]]
        weaknesses.append("Contact details are incomplete: no " + ", ".join(absent) + ".")
        suggestions.append("Add your " + " and ".join(absent[:2]) + " to the header so recruiters can verify your work.")

    if f["words"] < 300:
        weaknesses.append(f"The resume is thin ({f['words']} words); it under-sells your work.")
        suggestions.append("Expand each project with 2-3 bullets covering the problem, your approach and the result.")
    elif f["words"] > 800:
        weaknesses.append(f"The resume is long ({f['words']} words) for a fresher profile.")
        suggestions.append("Trim to one page: keep the 3 strongest projects and remove generic statements.")
    else:
        strengths.append("Length is appropriate for a one-page fresher resume.")

    if "Summary" not in f["sections"]:
        suggestions.append("Add a two-line summary naming your target role and strongest skills.")

    return strengths[:6], weaknesses[:6], suggestions[:7]


def _builtin(text: str) -> dict:
    facts = _facts(text)
    scores = _score_rubric(facts)
    strengths, weaknesses, suggestions = _feedback(facts, scores)
    return {
        "score": sum(scores.values()),
        "breakdown": [{"label": label, "score": scores[key], "max": maximum} for key, label, maximum in RUBRIC],
        "skills": facts["skills"],
        "strengths": strengths,
        "weaknesses": weaknesses,
        "suggestions": suggestions,
        "engine": llm.BUILTIN_ENGINE,
    }


def _str_list(value, limit: int) -> list[str]:
    if not isinstance(value, list):
        return []
    return [str(item).strip()[:400] for item in value if str(item).strip()][:limit]


def _with_llm(text: str, baseline: dict) -> dict | None:
    rubric_lines = "\n".join(f'- "{key}": {label} (0-{maximum})' for key, label, maximum in RUBRIC)
    prompt = (
        "Evaluate this fresher/campus-placement resume. Score each rubric category strictly and "
        "give specific, actionable feedback that refers to the actual content.\n\n"
        f"Rubric:\n{rubric_lines}\n\n"
        'Reply with JSON: {"scores": {<rubric key>: <integer>}, "strengths": [3-6 strings], '
        '"weaknesses": [3-6 strings], "suggestions": [4-7 strings]}\n\n'
        f"RESUME:\n{text[:12000]}"
    )
    data = llm.generate_json(prompt, system="You are an experienced technical recruiter and ATS expert.")
    if not data or not isinstance(data.get("scores"), dict):
        return None
    try:
        scores = {key: max(0, min(maximum, int(round(float(data["scores"][key]))))) for key, _l, maximum in RUBRIC}
    except (KeyError, TypeError, ValueError):
        return None
    strengths, weaknesses, suggestions = (_str_list(data.get(k), 7) for k in ("strengths", "weaknesses", "suggestions"))
    if not (strengths and suggestions):
        return None
    return {
        "score": sum(scores.values()),
        "breakdown": [{"label": label, "score": scores[key], "max": maximum} for key, label, maximum in RUBRIC],
        "skills": baseline["skills"],
        "strengths": strengths,
        "weaknesses": weaknesses,
        "suggestions": suggestions,
        "engine": llm.engine_label(),
    }


def analyze(text: str) -> dict:
    baseline = _builtin(text)
    return _with_llm(text, baseline) or baseline


def build_report(resume) -> str:
    """Plain-text report offered as a download from the resume page."""
    rule = "=" * 64
    lines = [
        rule, "PrepIQ - Resume Analysis Report", rule,
        f"File      : {resume.filename}",
        f"Analysed  : {resume.created_at.strftime('%d %b %Y, %H:%M')} UTC",
        f"Engine    : {resume.engine}",
        f"Score     : {resume.score} / 100", "",
        "SCORE BREAKDOWN", "-" * 64,
    ]
    lines += [f"  {item['label']:<28}{item['score']:>3} / {item['max']}" for item in resume.breakdown]
    for heading, items in (("SKILLS DETECTED", [", ".join(resume.skills) or "None detected"]),
                           ("STRENGTHS", resume.strengths), ("WEAKNESSES", resume.weaknesses),
                           ("SUGGESTIONS", resume.suggestions)):
        lines += ["", heading, "-" * 64]
        lines += [f"  - {item}" for item in items] or ["  - None"]
    return "\n".join(lines) + "\n"
