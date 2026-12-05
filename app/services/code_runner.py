"""Online code execution and evaluation.

Backends (CODE_RUNNER):
* "local"    - runs the submission in an isolated subprocess with a hard timeout. Intended for
               local/academic deployments; see the README security note before exposing publicly.
* "judge0"   - sends the submission to a Judge0 CE instance (JUDGE0_URL), as named in the project deck.
* "disabled" - code execution is turned off.
"""
import json
import logging
import os
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request

from flask import current_app

log = logging.getLogger(__name__)

MAX_OUTPUT_CHARS = 8000
JUDGE0_WAIT_SECONDS = 30
JUDGE0_POLL_SECONDS = 0.8
LANGUAGES = {
    "python": {"label": "Python 3", "file": "main.py", "judge0_id": 71, "mode": "python"},
    "javascript": {"label": "JavaScript (Node.js)", "file": "main.js", "judge0_id": 63, "mode": "javascript"},
}


class RunnerUnavailable(Exception):
    """Raised with a user-facing message when code cannot be executed."""


def mode() -> str:
    configured = current_app.config["CODE_RUNNER"]
    if configured == "judge0" and not current_app.config["JUDGE0_URL"]:
        return "disabled"  # never fall back to running untrusted code on this machine
    return configured if configured in {"local", "judge0", "disabled"} else "disabled"


def available_languages() -> dict:
    """Languages that can actually run in the current environment."""
    if mode() == "disabled":
        return {}
    if mode() == "judge0":
        return LANGUAGES
    return {key: spec for key, spec in LANGUAGES.items() if key == "python" or shutil.which("node")}


def _command(language: str, path: str) -> list[str]:
    if language == "python":
        return [sys.executable, "-I", "-X", "utf8", path]  # -I: isolated from user site and env vars
    return [shutil.which("node"), "--max-old-space-size=128", path]


def _run_local(language: str, code: str, stdin: str, timeout: float) -> dict:
    spec = LANGUAGES[language]
    with tempfile.TemporaryDirectory(prefix="prepiq_run_") as workdir:
        path = os.path.join(workdir, spec["file"])
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(code)
        env = {"PATH": os.environ.get("PATH", ""), "SYSTEMROOT": os.environ.get("SYSTEMROOT", ""),
               "PYTHONIOENCODING": "utf-8", "TEMP": workdir, "TMP": workdir}
        started = time.perf_counter()
        try:
            proc = subprocess.run(
                _command(language, path), input=stdin, capture_output=True, text=True, encoding="utf-8",
                errors="replace", timeout=timeout, cwd=workdir, env=env,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except subprocess.TimeoutExpired:
            return {"status": "timeout", "stdout": "", "stderr": f"Time limit of {timeout:g}s exceeded.",
                    "ms": int(timeout * 1000)}
        elapsed = int((time.perf_counter() - started) * 1000)
        stderr = proc.stderr.replace(workdir + os.sep, "").replace(workdir, "")
        return {"status": "ok" if proc.returncode == 0 else "runtime_error",
                "stdout": proc.stdout[:MAX_OUTPUT_CHARS], "stderr": stderr[-MAX_OUTPUT_CHARS:], "ms": elapsed}


def _judge0_call(path: str, body: dict | None = None) -> dict:
    # Judge0's CDN rejects the default urllib user agent.
    headers = {"Content-Type": "application/json", "User-Agent": "PrepIQ/1.0"}
    if current_app.config["JUDGE0_API_KEY"]:
        headers["X-Auth-Token"] = current_app.config["JUDGE0_API_KEY"]
        headers["X-RapidAPI-Key"] = current_app.config["JUDGE0_API_KEY"]
    request = urllib.request.Request(
        current_app.config["JUDGE0_URL"] + path, headers=headers,
        data=json.dumps(body).encode("utf-8") if body is not None else None,
    )
    with urllib.request.urlopen(request, timeout=15) as response:
        return json.loads(response.read().decode("utf-8"))


def _run_judge0(language: str, code: str, stdin: str, timeout: float) -> dict:
    """Submit, then poll for the verdict (synchronous waiting is unreliable on shared instances)."""
    body = {"source_code": code, "language_id": LANGUAGES[language]["judge0_id"],
            "stdin": stdin, "cpu_time_limit": timeout}
    try:
        token = _judge0_call("/submissions?base64_encoded=false&wait=false", body)["token"]
        deadline = time.monotonic() + JUDGE0_WAIT_SECONDS
        while True:
            time.sleep(JUDGE0_POLL_SECONDS)
            data = _judge0_call(f"/submissions/{token}?base64_encoded=false")
            if (data.get("status") or {}).get("id", 13) > 2:  # 1 = queued, 2 = processing
                break
            if time.monotonic() > deadline:
                raise TimeoutError("submission still queued")
    except (urllib.error.URLError, TimeoutError, ValueError, KeyError, TypeError) as exc:
        log.warning("Judge0 request failed: %s", exc)
        raise RunnerUnavailable("The code execution service is unreachable. Try again shortly.") from exc
    status_id = (data.get("status") or {}).get("id", 13)
    status = "ok" if status_id in (3, 4) else ("timeout" if status_id == 5 else "runtime_error")
    stderr = data.get("stderr") or data.get("compile_output") or data.get("message") or ""
    return {"status": status, "stdout": (data.get("stdout") or "")[:MAX_OUTPUT_CHARS],
            "stderr": stderr[-MAX_OUTPUT_CHARS:], "ms": int(float(data.get("time") or 0) * 1000)}


def run(language: str, code: str, stdin: str = "") -> dict:
    if mode() == "disabled":
        raise RunnerUnavailable("Code execution is disabled on this server.")
    if language not in available_languages():
        raise RunnerUnavailable(f"{language.title()} is not available on this server.")
    timeout = current_app.config["CODE_TIMEOUT_SECONDS"]
    runner = _run_judge0 if mode() == "judge0" else _run_local
    return runner(language, code, stdin, timeout)


def _normalise(output: str) -> str:
    return "\n".join(line.rstrip() for line in output.strip().replace("\r\n", "\n").split("\n"))


def judge(language: str, code: str, test_cases: list, reveal_all: bool = False) -> dict:
    """Run code against test cases. Hidden cases never leak their input or expected output."""
    results, passed, total_ms, verdict = [], 0, 0, "accepted"
    for number, case in enumerate(test_cases, start=1):
        outcome = run(language, code, case.input)
        total_ms += outcome["ms"]
        correct = outcome["status"] == "ok" and _normalise(outcome["stdout"]) == _normalise(case.expected)
        passed += correct
        case_status = "passed" if correct else ("wrong_answer" if outcome["status"] == "ok" else outcome["status"])
        if not correct and verdict == "accepted":
            verdict = case_status
        entry = {"number": number, "status": case_status, "ms": outcome["ms"], "hidden": not (case.is_sample or reveal_all)}
        if not entry["hidden"]:
            entry.update(input=case.input, expected=case.expected, output=outcome["stdout"], stderr=outcome["stderr"])
        results.append(entry)
        if outcome["status"] == "timeout":
            break  # do not keep burning the time limit on every remaining case
    return {"status": verdict, "passed": passed, "total": len(test_cases), "runtime_ms": total_ms, "results": results}
