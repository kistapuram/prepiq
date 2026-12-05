from flask import Blueprint, render_template
from flask_login import current_user, login_required

from ..extensions import db
from ..models import ChatMessage
from ..services import assistant, readiness_engine
from ..utils.http import api, json_body, ok
from ..utils.validators import ValidationError, clean_multiline
from ..utils.ratelimit import rate_limit

bp = Blueprint("assistant", __name__)

MAX_STORED_MESSAGES = 200


@bp.get("/assistant")
@login_required
def index():
    messages = current_user.chat_messages.order_by(ChatMessage.id).all()
    return render_template(
        "pages/assistant.html", messages=[m.to_dict() for m in messages],
        prompts=assistant.SUGGESTED_PROMPTS, readiness=readiness_engine.compute(current_user),
        max_chars=assistant.MAX_MESSAGE_CHARS,
    )


@bp.post("/api/assistant/message")
@login_required
@rate_limit("ai", 40, 3600, by_user=True)
@api
def message():
    text = clean_multiline(json_body().get("message"), assistant.MAX_MESSAGE_CHARS)
    if not text:
        raise ValidationError({"message": "Type a message first."})

    answer, engine = assistant.reply(current_user, text)
    db.session.add(ChatMessage(user_id=current_user.id, role="user", content=text))
    reply = ChatMessage(user_id=current_user.id, role="assistant", content=answer, engine=engine)
    db.session.add(reply)
    db.session.flush()

    # Keep the stored conversation bounded.
    overflow = current_user.chat_messages.count() - MAX_STORED_MESSAGES
    if overflow > 0:
        oldest = current_user.chat_messages.order_by(ChatMessage.id).limit(overflow).all()
        for old in oldest:
            db.session.delete(old)
    db.session.commit()
    return ok(reply=reply.to_dict())


@bp.delete("/api/assistant/history")
@login_required
def clear_history():
    current_user.chat_messages.delete()
    db.session.commit()
    return ok(message="Conversation cleared.")
