"""Resume-to-job matching: match percentage, matching/missing skills and skill-gap advice."""
from . import llm
from .skills import advice_for, canonical, cosine_similarity, extract_skills

MIN_JD_CHARS = 80
SKILL_WEIGHT = 0.75  # share of the score driven by required-skill coverage
TEXT_WEIGHT = 0.25  # share driven by overall wording similarity
FULL_SIMILARITY = 0.45  # cosine similarity treated as a perfect textual match


def _builtin(resume_text: str, resume_skills: set[str], job_description: str) -> dict:
    required = extract_skills(job_description)
    matching = [s for s in required if s in resume_skills]
    missing = [s for s in required if s not in resume_skills]
    similarity = min(1.0, cosine_similarity(resume_text, job_description) / FULL_SIMILARITY)

    if required:
        percent = 100 * (SKILL_WEIGHT * len(matching) / len(required) + TEXT_WEIGHT * similarity)
    else:
        percent = 100 * similarity  # no recognisable skills in the JD: wording similarity only

    return {
        "match_percent": int(round(max(0, min(100, percent)))),
        "matching_skills": matching,
        "missing_skills": missing,
        "recommendations": [{"skill": s, "advice": advice_for(s)} for s in missing[:8]],
        "engine": llm.BUILTIN_ENGINE,
    }


def _skill_list(value) -> list[str]:
    if not isinstance(value, list):
        return []
    seen, result = set(), []
    for item in value:
        name = canonical(str(item))[:40]
        if name and name.lower() not in seen:
            seen.add(name.lower())
            result.append(name)
    return result[:25]


def _with_llm(resume_text: str, job_description: str) -> dict | None:
    prompt = (
        "Compare the resume with the job description.\n"
        'Reply with JSON: {"match_percent": <integer 0-100>, "matching_skills": [skills required by the job '
        'that the resume demonstrates], "missing_skills": [skills required by the job that the resume lacks], '
        '"recommendations": [{"skill": <a missing skill>, "advice": <one concrete step to close the gap>}]}\n'
        "Only list skills that the job description actually asks for.\n\n"
        f"JOB DESCRIPTION:\n{job_description[:8000]}\n\nRESUME:\n{resume_text[:10000]}"
    )
    data = llm.generate_json(prompt, system="You are a technical recruiter screening campus candidates.")
    if not data:
        return None
    try:
        percent = max(0, min(100, int(round(float(data["match_percent"])))))
    except (KeyError, TypeError, ValueError):
        return None
    recommendations = [
        {"skill": canonical(str(r.get("skill", "")))[:40], "advice": str(r.get("advice", "")).strip()[:400]}
        for r in data.get("recommendations", []) if isinstance(r, dict) and r.get("skill") and r.get("advice")
    ][:8]
    return {
        "match_percent": percent,
        "matching_skills": _skill_list(data.get("matching_skills")),
        "missing_skills": _skill_list(data.get("missing_skills")),
        "recommendations": recommendations,
        "engine": llm.engine_label(),
    }


def match(resume_text: str, profile_skills: list[str], job_description: str) -> dict:
    """Compare a resume (plus skills listed on the profile) against a job description."""
    resume_skills = set(extract_skills(resume_text)) | {canonical(s) for s in profile_skills}
    combined = resume_text + "\nSkills: " + ", ".join(profile_skills)
    return _with_llm(combined, job_description) or _builtin(resume_text, resume_skills, job_description)
