"""Verständliche Antworten auf Fehler, die außerhalb der eigentlichen Seiten entstehen."""

from flask import jsonify, render_template, request
from flask_restful import Api
from flask_wtf.csrf import CSRFError
from werkzeug.exceptions import HTTPException, NotFound, RequestEntityTooLarge, TooManyRequests

from translations import get_translation
from utils.session_helpers import get_current_language


def _describe(error):
    """(Übersetzungsschlüssel, Status) oder None für alle übrigen Fehler."""
    if isinstance(error, CSRFError):
        return "js.error.session", 401  # bei 401 öffnet common.js die Anmeldung und holt so ein neues Token
    if isinstance(error, TooManyRequests):
        return "error.too_many", 429
    if isinstance(error, RequestEntityTooLarge):
        return "error.too_large", 413
    if isinstance(error, NotFound):
        return "error.not_found", 404
    return None


class LocalizedApi(Api):
    """Flask-RESTful beantwortet Fehler unter /api selbst und sonst auf Englisch."""

    def handle_error(self, e):
        known = _describe(e)
        if known is None:
            return super().handle_error(e)
        key, status = known
        return self.make_response({"message": get_translation(key, get_current_language())}, status)


def handle_http_error(error: HTTPException):
    known = _describe(error)
    if known is None:
        return error
    key, status = known
    if request.headers.get("X-Requested-With") == "fetch":
        return jsonify(message=get_translation(key, get_current_language())), status
    return render_template("error.html", message_key=key), status
