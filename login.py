import hashlib
import secrets
from typing import Optional
from functools import wraps
from time import time
from flask import jsonify, session, redirect, request
from sqlalchemy.exc import IntegrityError
from werkzeug.security import generate_password_hash, check_password_hash
from models import db, users, token, update_expire_time
from constants import PENDING_INVITE, USERID, TOKEN, USERNAME_REGEX
from translations import get_translation
from utils.session_helpers import get_current_language


DUMMY_HASH = generate_password_hash("dummy-password-for-timing-protection")
COMMON_PASSWORDS = {
    "12345678", "123456789", "1234567890", "password", "passwort",
    "qwertyuiop", "qwertzuiop", "admin123", "letmein123", "welcome123"
}


def hash_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def hash_pw(password: str) -> str:
    """Erstellt einen sicheren Passwort-Hash mit Salt (scrypt/pbkdf2)."""
    return generate_password_hash(password)


def checkuser(username: str, password: str) -> bool:
    user = db.session.query(users).filter(users.username == username).first() if check_username(username) else None
    if user is None or not user.password:
        check_password_hash(DUMMY_HASH, password)
        return False

    return check_password_hash(user.password, password)


def check_username(username: str) -> bool:
    return USERNAME_REGEX.fullmatch(username) is not None


def start_session(user: users):
    """Meldet das Konto in dieser Session an; eine offene Einladung bleibt erhalten."""
    pending_invite = session.get(PENDING_INVITE)
    session.clear()
    session.permanent = True
    if pending_invite:
        session[PENDING_INVITE] = pending_invite
    raw_token = secrets.token_urlsafe(96)
    session[USERID] = user.id
    session[TOKEN] = raw_token
    db.session.query(token).filter(token.expiretime < int(time())).delete()
    db.session.add(token(userid=user.id, token=hash_token(raw_token)))
    db.session.commit()


def change_username(user: users, new_username: Optional[str]):
    """Die change_-Funktionen liefern den Übersetzungsschlüssel des Fehlers oder None."""
    new_username = (new_username or "").strip()
    if not check_username(new_username):
        return "auth.username_invalid"
    if db.session.query(users).filter(users.username == new_username, users.id != user.id).first():
        return "auth.error.username_exists"

    user.username = new_username
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return "auth.error.username_exists"
    return None


def change_password(user: users, cur_pw, new_pw, new_pw_confirm):
    if not checkuser(user.username, cur_pw or ""):
        return "auth.error.wrong_password"
    error = password_error(new_pw or "", new_pw_confirm or "")
    if error:
        return error

    user.password = hash_pw(new_pw)
    # Alle Geräte abmelden
    db.session.query(token).filter(token.userid == user.id).delete()
    db.session.commit()
    session.clear()
    return None


def password_error(password_1: str, password_2: str) -> Optional[str]:
    if password_1 != password_2:
        return "auth.password_mismatch"
    if len(password_1) < 10:
        return "auth.password_min_length"
    if password_1.lower() in COMMON_PASSWORDS:
        return "auth.error.password_common"
    return None


def registration_error(username: str, password_1: str, password_2: str) -> Optional[str]:
    """Liefert den Übersetzungsschlüssel des ersten Fehlers oder None, wenn alles gültig ist."""
    if not check_username(username):
        return "auth.username_invalid"
    error = password_error(password_1, password_2)
    if error:
        return error
    if db.session.query(users).filter(users.username == username).first():
        return "auth.error.username_exists"
    return None


def _get_valid_token():
    """Prüft, ob User-ID und Session-Token existieren, zusammenpassen und nicht abgelaufen sind."""
    user_id = session.get(USERID)
    session_token = session.get(TOKEN)
    if not user_id or not session_token:
        return None

    token_hash = hash_token(session_token)
    return db.session.query(token).filter(
        token.userid == user_id,
        token.token == token_hash,
        token.expiretime > int(time())
    ).first()


def loginChecker(func):
    @wraps(func)
    def wrapper(*args, **kwargs):
        existingToken = _get_valid_token()
        if existingToken:
            existingToken.expiretime = update_expire_time()
            db.session.commit()
            session.permanent = True
            session.modified = True
            return redirect("/home")
        return func(*args, **kwargs)
    return wrapper


def validTokenChecker(func):
    @wraps(func)
    def wrapper(*args, **kwargs):
        existingToken = _get_valid_token()
        if existingToken:
            existingToken.expiretime = update_expire_time()
            db.session.commit()
            session.permanent = True
            session.modified = True
            return func(*args, **kwargs)
        pending_invite = session.get(PENDING_INVITE)
        session.clear()
        if pending_invite:
            session[PENDING_INVITE] = pending_invite
        if request.headers.get("X-Requested-With") == "fetch":
            return jsonify(message=get_translation("js.error.session", get_current_language())), 401
        return redirect("/login")
    return wrapper


def logoutUser(currentToken):
    # Abgelaufene Tokens direkt per Bulk-Delete bereinigen
    db.session.query(token).filter(token.expiretime < int(time())).delete()

    if currentToken:
        token_hash = hash_token(currentToken)
        delToken = db.session.query(token).filter(token.token == token_hash).first()
        if delToken:
            db.session.delete(delToken)

    db.session.commit()
    session.pop(TOKEN, None)
    session.pop(USERID, None)
    return redirect("/login")


def get_authenticated_api_user_id() -> Optional[int]:
    """Prüft für API-Aufrufe das Session-Token inklusive Ablaufzeit."""
    valid_session_token = _get_valid_token()
    if valid_session_token:
        valid_session_token.expiretime = update_expire_time()
        db.session.commit()
        session.permanent = True
        return valid_session_token.userid

    return None
