from flask import Blueprint, render_template, redirect, request, session, url_for
from sqlalchemy.exc import IntegrityError
from models import db, users
from constants import PENDING_INVITE, TOKEN
from extensions import limiter
from login import (
    _get_valid_token, checkuser, hash_pw, loginChecker, logoutUser, registration_error, start_session,
)
from utils.household_service import household_for_invite

auth_bp = Blueprint('auth', __name__)


def _login_name():
    return "login:" + (request.form.get("username_input") or "").strip()[:30]


def _page(template, error=None):
    # Wer über einen Einladungslink kommt, sieht, wofür er sich anmeldet
    pending_invite = session.get(PENDING_INVITE)
    return render_template(
        template, error=error,
        invited_to=household_for_invite(pending_invite) if pending_invite else None,
    )


def _after_login():
    pending_invite = session.pop(PENDING_INVITE, None)
    if pending_invite:
        return redirect(url_for("household.invite", raw_token=pending_invite))
    return redirect("/home")


@auth_bp.route('/')
def index():
    if _get_valid_token():
        return redirect("/home")
    return redirect("/login")


@auth_bp.route('/login', methods=["GET", "POST"])
@limiter.limit("10 per minute", methods=["POST"])
# Fehlversuche je Konto, auch wenn sie von vielen Adressen kommen
@limiter.limit("30 per hour", key_func=_login_name, methods=["POST"], deduct_when=lambda response: response.status_code == 200)
@loginChecker
def login():
    if request.method == "POST":
        username = (request.form.get("username_input") or "").strip()
        password = request.form.get("password_input")
        if username and password and checkuser(username, password):
            start_session(db.session.query(users).filter(users.username == username).first())
            return _after_login()
        return _page('login.html', "auth.error.invalid_credentials")
    return _page('login.html')


@auth_bp.route('/register', methods=["GET", "POST"])
@limiter.limit("5 per minute", methods=["POST"])
@loginChecker
def register():
    if request.method == "POST":
        username = (request.form.get("username_input") or "").strip()
        password_1 = request.form.get("password_input_1") or ""
        password_2 = request.form.get("password_input_2") or ""

        if not request.form.get("terms_checkbox"):
            return _page('register.html', "auth.error.terms_required")
        error = registration_error(username, password_1, password_2)
        if error:
            return _page('register.html', error)

        user = users(username=username, password=hash_pw(password_1), display_name=username)
        db.session.add(user)
        try:
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            return _page('register.html', "auth.error.username_exists")
        start_session(user)
        return _after_login()
    return _page('register.html')


@auth_bp.route("/logout", methods=["POST"])
def logout():
    return logoutUser(session.get(TOKEN))
