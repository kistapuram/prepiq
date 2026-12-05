"""Small helpers that keep JSON API routes consistent."""
from functools import wraps

from flask import abort, jsonify, request
from flask_login import current_user

from ..extensions import db
from .validators import ValidationError


def ok(status: int = 200, **payload):
    return jsonify(ok=True, **payload), status


def fail(message: str, status: int = 400, **extra):
    return jsonify(ok=False, error=message, **extra), status


def json_body() -> dict:
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise ValidationError({"body": "Send the request as JSON."})
    return data


def api(view):
    """Turn ValidationError into a 422 JSON response with per-field messages."""

    @wraps(view)
    def wrapper(*args, **kwargs):
        try:
            return view(*args, **kwargs)
        except ValidationError as exc:
            db.session.rollback()
            return fail(exc.message, 422, fields=exc.errors)

    return wrapper


def owned_or_404(model, object_id: int):
    """Fetch a row that belongs to the signed-in user; anything else is a 404."""
    row = db.session.get(model, object_id)
    if row is None or row.user_id != current_user.id:
        abort(404)
    return row
