from datetime import datetime, timezone


def time_ago(value: datetime | None) -> str:
    if not value:
        return ""
    seconds = int((datetime.now(timezone.utc).replace(tzinfo=None) - value).total_seconds())
    if seconds < 60:
        return "just now"
    for unit, size in (("d", 86400), ("h", 3600), ("m", 60)):
        if seconds >= size:
            count = seconds // size
            if unit == "d" and count > 30:
                return value.strftime("%d %b %Y")
            return f"{count}{unit} ago"
    return "just now"


def score_tone(score) -> str:
    """Map a 0-100 score to a status tone used by badges, rings and bars."""
    if score is None:
        return "muted"
    if score >= 75:
        return "success"
    if score >= 50:
        return "warning"
    return "danger"
