"""In-memory sliding-window rate limiting.

State is per process, which is enough for a single-instance deployment (one gunicorn
worker with threads). A multi-instance deployment would need a shared store.
"""
import threading
import time
from collections import defaultdict, deque
from functools import wraps

from flask import abort, current_app, request
from flask_login import current_user

_hits: dict[str, deque] = defaultdict(deque)
_lock = threading.Lock()
_MAX_KEYS = 10_000


def allow(key: str, limit: int, window: float, now: float | None = None) -> bool:
    now = time.monotonic() if now is None else now
    with _lock:
        if len(_hits) > _MAX_KEYS:
            for stale in [k for k, q in _hits.items() if not q or now - q[-1] > 3600]:
                del _hits[stale]
        queue = _hits[key]
        while queue and now - queue[0] >= window:
            queue.popleft()
        if len(queue) >= limit:
            return False
        queue.append(now)
        return True


def reset() -> None:
    with _lock:
        _hits.clear()


def rate_limit(name: str, limit: int, window: int, by_user: bool = False):
    """Limit state-changing requests per client IP, or per signed-in user."""

    def decorator(view):
        @wraps(view)
        def wrapper(*args, **kwargs):
            if current_app.config["RATELIMIT_ENABLED"] and request.method != "GET":
                who = f"u{current_user.id}" if by_user and current_user.is_authenticated else request.remote_addr
                if not allow(f"{name}:{who}", limit, window):
                    abort(429)
            return view(*args, **kwargs)

        return wrapper

    return decorator
