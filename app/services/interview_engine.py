"""Text-based AI mock interview: evaluates typed answers on clarity, relevance and specificity."""
import re

from . import llm
from .skills import extract_skills, tokens

MAX_ANSWER_CHARS = 4000
QUESTIONS_PER_SESSION = 5

FILLERS = ("basically", "actually", "like i said", "you know", "kind of", "sort of", "i guess", "stuff", "things like that")
STRUCTURE_MARKERS = ("first", "second", "then", "finally", "because", "therefore", "so that", "as a result", "however", "for example")
STAR_MARKERS = ("situation", "task", "action", "result", "outcome", "learned", "challenge", "impact")
EXAMPLE_MARKERS = ("for example", "for instance", "such as", "in my project", "during my internship", "when i", "i built", "i led", "i implemented", "i designed")


def _clamp(value: float) -> float:
    return round(max(0.0, min(10.0, value)), 1)


def _builtin(question, answer: str) -> dict:
    lower = answer.lower()
    words = re.findall(r"[A-Za-z0-9'+#-]+", answer)
    count = len(words)
    sentences = [s for s in re.split(r"[.!?]+", answer) if s.strip()]
    avg_sentence = count / max(1, len(sentences))

    if count < 8:
        tips = ["Your answer is too short to evaluate. Aim for 60-150 words covering context, what you did and the result."]
        return {"clarity": 1.0, "relevance": 1.0, "specificity": 1.0, "score": 10.0,
                "feedback": "The answer is too brief to show your thinking.", "tips": tips,
                "engine": llm.BUILTIN_ENGINE}

    # Clarity: sensible length, readable sentences, signposting, few fillers.
    clarity = 4.0
    clarity += 2.5 if 50 <= count <= 220 else (1.2 if 25 <= count < 50 or 220 < count <= 320 else 0)
    clarity += 1.5 if 8 <= avg_sentence <= 26 else 0
    clarity += min(2.0, 0.7 * sum(m in lower for m in STRUCTURE_MARKERS))
    filler_hits = sum(lower.count(f) for f in FILLERS)
    clarity -= min(2.0, 0.6 * filler_hits)

    # Relevance: coverage of the concepts the question is looking for.
    answer_tokens = set(tokens(answer))
    keywords = [k.lower() for k in (question.keywords or [])]
    hit = [k for k in keywords if all(part in answer_tokens or part in lower for part in k.split())]
    coverage = len(hit) / len(keywords) if keywords else 0.0
    question_overlap = len(set(tokens(question.text)) & answer_tokens)
    relevance = 2.5 + 6.0 * min(1.0, coverage / 0.6) + min(1.5, 0.5 * question_overlap)

    # Specificity: numbers, named technologies, concrete examples, outcome language.
    numbers = len(re.findall(r"\b\d+(\.\d+)?%?", answer))
    named = len(extract_skills(answer))
    examples = sum(m in lower for m in EXAMPLE_MARKERS)
    star = sum(m in lower for m in STAR_MARKERS)
    specificity = 2.5 + min(2.5, 1.25 * numbers) + min(2.0, 0.7 * named) + min(2.0, 1.0 * examples) + min(1.5, 0.5 * star)

    clarity, relevance, specificity = _clamp(clarity), _clamp(relevance), _clamp(specificity)

    tips = []
    if count < 50:
        tips.append(f"Expand the answer ({count} words). 60-150 words lets you give context, action and result.")
    if count > 220:
        tips.append("Tighten the answer; lead with your main point and cut repetition so it fits in about 90 seconds.")
    if filler_hits:
        tips.append("Remove filler phrases (basically, actually, kind of); they weaken otherwise good points.")
    if keywords and coverage < 0.5:
        missed = [k for k in keywords if k not in hit][:4]
        tips.append("Address what the question is really testing; you did not touch on: " + ", ".join(missed) + ".")
    if not numbers:
        tips.append("Quantify at least one point: a metric, team size, duration or measurable outcome.")
    if not examples:
        tips.append("Anchor the answer in one real example from a project, internship or coursework.")
    if question.category != "technical" and star < 2:
        tips.append("Use the STAR structure: Situation, Task, Action, Result.")
    if not tips:
        tips.append("Strong answer. Practise delivering it aloud in under two minutes to keep it crisp.")

    verdict = lambda v: "strong" if v >= 7.5 else ("adequate" if v >= 5 else "weak")  # noqa: E731
    feedback = (
        f"Clarity is {verdict(clarity)}, relevance is {verdict(relevance)} and specificity is {verdict(specificity)}. "
        + (question.guidance or "")
    ).strip()

    return {"clarity": clarity, "relevance": relevance, "specificity": specificity,
            "score": round((clarity + relevance + specificity) / 3 * 10, 1),
            "feedback": feedback, "tips": tips[:4], "engine": llm.BUILTIN_ENGINE}


def _with_llm(question, answer: str, role: str) -> dict | None:
    prompt = (
        f"Mock interview for the role: {role or 'Software Engineer (fresher)'}.\n"
        f"Question ({question.category}): {question.text}\n"
        f"A strong answer covers: {question.guidance}\n\n"
        f"Candidate's typed answer:\n{answer}\n\n"
        "Score the answer from 0 to 10 on each of: clarity (structure and readability), relevance (answers the "
        "question asked), specificity (concrete examples, numbers, named technologies).\n"
        'Reply with JSON: {"clarity": <number>, "relevance": <number>, "specificity": <number>, '
        '"feedback": <2-3 sentence assessment>, "tips": [2-4 specific improvement tips]}'
    )
    data = llm.generate_json(prompt, system="You are a fair but demanding campus-placement interviewer.")
    if not data:
        return None
    try:
        clarity, relevance, specificity = (_clamp(float(data[k])) for k in ("clarity", "relevance", "specificity"))
    except (KeyError, TypeError, ValueError):
        return None
    tips = [str(t).strip()[:300] for t in data.get("tips", []) if str(t).strip()][:4] if isinstance(data.get("tips"), list) else []
    feedback = str(data.get("feedback", "")).strip()[:900]
    if not feedback:
        return None
    return {"clarity": clarity, "relevance": relevance, "specificity": specificity,
            "score": round((clarity + relevance + specificity) / 3 * 10, 1),
            "feedback": feedback, "tips": tips, "engine": llm.engine_label()}


def evaluate(question, answer: str, role: str = "") -> dict:
    if len(re.findall(r"\w+", answer)) < 8:
        return _builtin(question, answer)  # nothing for the LLM to assess
    return _with_llm(question, answer, role) or _builtin(question, answer)


def summarize(session) -> tuple[float, str]:
    """Overall 0-100 score and a short summary for a finished session."""
    answers = [a for a in session.answers if a.score is not None]
    if not answers:
        return 0.0, "No answers were submitted."
    overall = round(sum(a.score for a in answers) / len(answers), 1)
    averages = {
        "clarity": sum(a.clarity for a in answers) / len(answers),
        "relevance": sum(a.relevance for a in answers) / len(answers),
        "specificity": sum(a.specificity for a in answers) / len(answers),
    }
    best, worst = max(averages, key=averages.get), min(averages, key=averages.get)
    summary = (
        f"You averaged {overall:.0f}/100 across {len(answers)} questions. "
        f"Your strongest dimension was {best} ({averages[best]:.1f}/10)"
    )
    if best != worst:
        summary += f"; focus next on {worst} ({averages[worst]:.1f}/10)."
    else:
        summary += "."
    return overall, summary
