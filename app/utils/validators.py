"""Server-side validation helpers shared by form and JSON routes."""
import re
from datetime import datetime
from urllib.parse import urlparse

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[A-Za-z]{2,}$")


class ValidationError(Exception):
    """Carries a {field: message} map back to the client."""

    def __init__(self, errors: dict[str, str]):
        super().__init__("; ".join(errors.values()))
        self.errors = errors

    @property
    def message(self) -> str:
        return next(iter(self.errors.values()))


def clean(value, max_length: int | None = None) -> str:
    text = " ".join(str(value or "").split())
    return text[:max_length] if max_length else text


def clean_multiline(value, max_length: int) -> str:
    return str(value or "").replace("\r\n", "\n").strip()[:max_length]


def validate_email(email: str) -> str | None:
    if not email:
        return "Email is required."
    if len(email) > 120 or not EMAIL_RE.match(email):
        return "Enter a valid email address."
    return None


def validate_password(password: str) -> str | None:
    if len(password) < 8:
        return "Password must be at least 8 characters."
    if len(password) > 128:
        return "Password must be at most 128 characters."
    if not re.search(r"[A-Za-z]", password) or not re.search(r"\d", password):
        return "Password must contain a letter and a number."
    return None


def validate_url(url: str, field: str = "Link") -> str | None:
    if not url:
        return None
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"} or "." not in parsed.netloc:
        return f"{field} must be a full URL starting with http:// or https://."
    return None


def parse_optional_int(value, field: str, low: int, high: int) -> int | None:
    if value in (None, ""):
        return None
    try:
        number = int(value)
    except (TypeError, ValueError):
        raise ValidationError({field: f"{field.replace('_', ' ').capitalize()} must be a whole number."})
    if not low <= number <= high:
        raise ValidationError({field: f"{field.replace('_', ' ').capitalize()} must be between {low} and {high}."})
    return number


def parse_optional_float(value, field: str, low: float, high: float) -> float | None:
    if value in (None, ""):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise ValidationError({field: f"{field.upper()} must be a number."})
    if not low <= number <= high:
        raise ValidationError({field: f"{field.upper()} must be between {low:g} and {high:g}."})
    return round(number, 2)


def current_year() -> int:
    return datetime.now().year
