from functools import wraps

from flask import g, request

from login import get_authenticated_api_user_id
from translations import get_translation
from utils.session_helpers import get_current_language


def fail(key, status=400):
    return {"message": get_translation(key, get_current_language())}, status


def api_login(func):
    @wraps(func)
    def wrapper(*args, **kwargs):
        g.user_id = get_authenticated_api_user_id()
        if g.user_id is None:
            return fail("js.error.session", 401)
        return func(*args, **kwargs)
    return wrapper


def is_storable(text):
    """PostgreSQL nimmt keine NUL-Zeichen und keine halben Emojis (einzelne Surrogates) an."""
    return "\x00" not in text and not any("\ud800" <= char <= "\udfff" for char in text)


def clean_text(value, max_length):
    """Getrimmter Text oder None, wenn er leer oder zu lang ist."""
    if not isinstance(value, str) or not is_storable(value):
        return None
    value = " ".join(value.split())
    return value if 0 < len(value) <= max_length else None


def json_payload():
    payload = request.get_json(silent=True)
    return payload if isinstance(payload, dict) else {}
