from flask import (
    Blueprint, abort, current_app, flash, get_flashed_messages, jsonify, redirect, render_template,
    request, session, url_for,
)

from api_resources.common import clean_text
from constants import DISPLAY_NAME_MAX, USERID
from extensions import limiter
from login import (
    _get_valid_token, change_password, change_username, checkuser, validTokenChecker,
)
from models import db, users
from translations import SUPPORTED_LANGUAGES
from utils.household_service import can_see_user, delete_account, get_memberships
from utils.images import USER_IMAGE_SIZE, clear_image, image_response, store_image, user_image_url
from utils.session_helpers import SUPPORTED_THEMES, get_current_user

profile_bp = Blueprint('profile', __name__)


def _save_profile(user):
    display_name = clean_text(request.form.get("display_name"), DISPLAY_NAME_MAX)
    if display_name is None:
        return "settings.error.display_name"
    uploaded_file = request.files.get("image")
    if uploaded_file and uploaded_file.filename:
        error = store_image(uploaded_file, user, USER_IMAGE_SIZE)
        if error:
            return error
    elif request.form.get("remove_image") == "true":
        clear_image(user)
    user.display_name = display_name
    db.session.commit()
    return None


@profile_bp.route('/profile', methods=["GET", "POST"])
@limiter.limit("20 per minute", methods=["POST"])
@validTokenChecker
def profile():
    user = get_current_user()
    if request.method == "POST":
        action = request.form.get("action")
        if action == "save-profile":
            error = _save_profile(user)
        elif action == "change-username":
            error = change_username(user, request.form.get("new_username"))
        elif action == "change-password":
            error = change_password(
                user, request.form.get("current-password"),
                request.form.get("new-password"), request.form.get("new-password-confirmation"),
            )
            if error is None:
                return redirect("/login")
        elif action == "delete-account":
            error = None if checkuser(user.username, request.form.get("password") or "") \
                else "auth.error.wrong_password"
            if error is None:
                delete_account(user.id)
                session.clear()
                return redirect("/login")
        else:
            abort(400)
        # Meldung liegt in der Session; nach dem Umleiten sendet Neuladen nichts doppelt
        flash(error or "settings.saved", "danger" if error else "success")
        return redirect(url_for("profile.profile"))

    return render_template(
        'profile.html', user=user, image_url=user_image_url(user),
        message=next(iter(get_flashed_messages(with_categories=True)), None),
        memberships=get_memberships(user.id),
    )


@profile_bp.route('/users/<int:user_id>/image')
@validTokenChecker
def user_image(user_id):
    if not can_see_user(session[USERID], user_id):
        abort(404)
    return image_response(db.session.query(users).filter_by(id=user_id).first())


def _save_preference(name: str, value, supported, column: str):
    """Speichert Sprache/Theme in Session, Cookie und (falls angemeldet) am Benutzer."""
    if not isinstance(value, str) or value not in supported:
        return jsonify(message="Ungültiger Wert"), 400

    session[name] = value
    if _get_valid_token():
        user = get_current_user()
        if user:
            setattr(user, column, value)
            db.session.commit()

    response = jsonify(success=True)
    response.set_cookie(
        name, value, max_age=365 * 24 * 3600, samesite='Lax', httponly=True,
        secure=current_app.config["SESSION_COOKIE_SECURE"],
    )
    return response


def _submitted_value(name: str):
    payload = request.get_json(silent=True)
    return payload.get(name) if isinstance(payload, dict) else None


@profile_bp.route('/set-language', methods=['POST'])
def set_language():
    return _save_preference('lang', _submitted_value('language'), SUPPORTED_LANGUAGES, 'language')


@profile_bp.route('/set-theme', methods=['POST'])
def set_theme():
    return _save_preference('theme', _submitted_value('theme'), SUPPORTED_THEMES, 'theme')
