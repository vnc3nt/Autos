from flask import g, session, request

from constants import USERID
from models import db, users
from translations import SUPPORTED_LANGUAGES, DEFAULT_LANGUAGE

SUPPORTED_THEMES = {'auto': 'Auto', 'dark': 'Darkmode', 'light': 'Lightmode'}


def get_current_user():
    user_id = session.get(USERID)
    if not user_id:
        return None
    if not hasattr(g, "_current_user"):
        g._current_user = db.session.query(users).filter_by(id=user_id).first()
    return g._current_user


def _preference(session_key, column, supported, default):
    """Reihenfolge: Session, Konto, Cookie, Standardwert."""
    value = session.get(session_key)
    if value in supported:
        return value
    user = get_current_user()
    if user and getattr(user, column) in supported:
        session[session_key] = getattr(user, column)
        return session[session_key]
    value = request.cookies.get(session_key)
    return value if value in supported else default


def get_current_language() -> str:
    return _preference('lang', 'language', SUPPORTED_LANGUAGES, DEFAULT_LANGUAGE)


def get_current_theme() -> str:
    return _preference('theme', 'theme', SUPPORTED_THEMES, 'auto')
