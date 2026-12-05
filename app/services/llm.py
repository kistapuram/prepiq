"""Optional Google Gemini client (the LLM named in the base paper).

All AI features call this module first. When no GEMINI_API_KEY is configured,
or the request fails, callers fall back to the deterministic built-in analyzers,
so the application is fully functional offline. Uses only the standard library.
"""
import json
import logging
import re
import time
import urllib.error
import urllib.request

from flask import current_app

from ..utils import ratelimit

log = logging.getLogger(__name__)

BUILTIN_ENGINE = "Built-in analyzer"
RETRY_SECONDS = 1.0
_ENDPOINT = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"


def is_enabled() -> bool:
    return bool(current_app.config.get("GEMINI_API_KEY"))


def engine_label() -> str:
    # Trimmed to fit the engine columns (PostgreSQL enforces their length).
    return f"Gemini ({current_app.config['GEMINI_MODEL']})"[:40] if is_enabled() else BUILTIN_ENGINE


def chat(messages: list[dict], system: str | None = None, json_mode: bool = False) -> str | None:
    """Send a conversation ([{role: user|assistant, content}]) and return the reply text, or None."""
    if not is_enabled():
        return None
    if not ratelimit.allow("llm:global", current_app.config["LLM_MAX_CALLS_PER_HOUR"], 3600):
        log.warning("Hourly Gemini budget used up; using the built-in analyzer.")
        return None
    body = {
        "contents": [
            {"role": "model" if m["role"] == "assistant" else "user", "parts": [{"text": m["content"]}]}
            for m in messages
        ],
        "generationConfig": {"temperature": 0.4, "maxOutputTokens": 8192},
    }
    if system:
        body["system_instruction"] = {"parts": [{"text": system}]}
    if json_mode:
        body["generationConfig"]["responseMimeType"] = "application/json"

    request = urllib.request.Request(
        _ENDPOINT.format(model=current_app.config["GEMINI_MODEL"]),
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json", "x-goog-api-key": current_app.config["GEMINI_API_KEY"]},
        method="POST",
    )
    for attempt in (1, 2):
        try:
            with urllib.request.urlopen(request, timeout=current_app.config["LLM_TIMEOUT_SECONDS"]) as response:
                payload = json.loads(response.read().decode("utf-8"))
            parts = payload["candidates"][0]["content"]["parts"]
            return "".join(p.get("text", "") for p in parts).strip() or None
        except urllib.error.HTTPError as exc:
            if exc.code == 503 and attempt == 1:  # brief overload: worth one more try
                time.sleep(RETRY_SECONDS)
                continue
            log.warning("Gemini request failed with HTTP %s; using the built-in analyzer.", exc.code)
        except (urllib.error.URLError, TimeoutError, KeyError, IndexError, ValueError) as exc:
            log.warning("Gemini request failed (%s); using the built-in analyzer.", type(exc).__name__)
        break
    return None


def generate(prompt: str, system: str | None = None) -> str | None:
    return chat([{"role": "user", "content": prompt}], system=system)


def generate_json(prompt: str, system: str | None = None) -> dict | None:
    """Ask for a JSON object; returns None when the model is unavailable or replies with invalid JSON."""
    text = chat([{"role": "user", "content": prompt}], system=system, json_mode=True)
    if not text:
        return None
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip())
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        log.warning("Gemini returned invalid JSON; using the built-in analyzer.")
        return None
    return data if isinstance(data, dict) else None
