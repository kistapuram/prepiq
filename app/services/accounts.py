"""Per-user settings and placement-officer accounts."""
import logging
import secrets

from ..extensions import db
from ..models import User, UserSettings

log = logging.getLogger(__name__)


def peek(user) -> UserSettings | None:
    return UserSettings.query.filter_by(user_id=user.id).first()


def settings_for(user) -> UserSettings:
    """Return the user's settings row, creating it (uncommitted) on first use."""
    row = peek(user)
    if row is None:
        row = UserSettings(user=user, public_slug=secrets.token_urlsafe(9))
        db.session.add(row)
    return row


def make_officer(user) -> None:
    settings_for(user).is_officer = True
    db.session.commit()


def bootstrap_officer(email: str, password: str) -> None:
    """Create the officer account named in the environment (for hosts without a shell).

    An existing account is promoted only if its password matches, so somebody who
    registered the address first cannot inherit officer access.
    """
    email = email.strip().lower()
    if not email or not password:
        return
    user = User.query.filter_by(email=email).first()
    if user is None:
        if len(password) < 8:
            log.warning("OFFICER_PASSWORD must be at least 8 characters; officer account not created.")
            return
        user = User(name="Placement Officer", email=email)
        user.set_password(password)
        db.session.add(user)
        db.session.flush()
    elif not user.check_password(password):
        log.warning("OFFICER_EMAIL is registered with a different password; officer access not granted.")
        return
    make_officer(user)
