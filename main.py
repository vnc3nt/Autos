import hashlib
import os
from datetime import timedelta
from functools import lru_cache
from urllib.parse import quote

from dotenv import load_dotenv

# Muss vor den Projekt-Imports laufen: extensions.py liest REDIS_URL beim Import.
load_dotenv()

from flask import Flask, request, session
from werkzeug.exceptions import HTTPException
from werkzeug.middleware.proxy_fix import ProxyFix
from werkzeug.utils import safe_join

from api import app as api_app
from constants import SCHEMA
from db_setup import ensure_schema
from extensions import csrf, limiter
from models import EXPIRE_TIME, db
from routes.auth import auth_bp
from routes.car import car_bp
from routes.home import home_bp
from routes.household import household_bp
from routes.legal import legal_bp
from routes.profile import profile_bp
from routes.pwa import pwa_bp
from translations import (
    SUPPORTED_LANGUAGES,
    get_translation,
    get_translations_with_prefix,
)
from utils.design import design_token
from utils.errors import handle_http_error
from utils.session_helpers import (
    SUPPORTED_THEMES,
    get_current_language,
    get_current_theme,
    get_current_user,
)

CAR_COLORS = [design_token(f"car-{number}") for number in range(1, 9)]


def _database_url():
    database_url = os.environ.get("DATABASE_URL")
    if database_url:
        # SQLAlchemy 2 kennt das verbreitete Kurzschema "postgres://" nicht mehr.
        if database_url.startswith("postgres://"):
            database_url = "postgresql://" + database_url.removeprefix("postgres://")
        return database_url

    values = {
        "uname": os.environ.get("uname"),
        "db": os.environ.get("db"),
        "password": os.environ.get("password"),
        "host": os.environ.get("host"),
    }
    missing = [name for name, value in values.items() if not value]
    if missing:
        raise RuntimeError(
            "Fehlende Supabase-Konfiguration in .env: "
            + ", ".join(missing)
            + ". Alternativ DATABASE_URL setzen."
        )
    port = os.environ.get("port", "6543")
    scheme = os.environ.get("scheme", "postgres")
    return (
        f"postgresql://{quote(values['uname'], safe='')}.{quote(values['db'], safe='')}:"
        f"{quote(values['password'], safe='')}@{values['host']}:{port}/{scheme}"
    )


app = Flask(__name__)
app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)
app.config["SQLALCHEMY_DATABASE_URI"] = _database_url()
app.config["SQLALCHEMY_ENGINE_OPTIONS"] = {
    "pool_pre_ping": True,
    "pool_recycle": 300,
    "connect_args": {"options": "-csearch_path=" + SCHEMA + ",public"},
}

secret_key = os.environ.get("SECRET_KEY")
if not secret_key:
    raise RuntimeError("KRITISCH: SECRET_KEY Umgebungsvariable ist nicht gesetzt!")

app.config.update(
    BUNDLE_ERRORS=True,
    SECRET_KEY=secret_key,
    PERMANENT_SESSION_LIFETIME=timedelta(seconds=EXPIRE_TIME),
    # Eigener Name, damit sich lokal parallel laufende Apps nicht gegenseitig abmelden
    SESSION_COOKIE_NAME="autos_session",
    SESSION_COOKIE_SECURE=os.environ.get("debug", "False") != "True",
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    MAX_CONTENT_LENGTH=2 * 1024 * 1024,
    # Token gilt so lange wie die Session; sonst schlägt in einer länger als eine
    # Stunde geöffneten App jedes Speichern fehl.
    WTF_CSRF_TIME_LIMIT=None,
)

db.init_app(app)
csrf.init_app(app)
limiter.init_app(app)
app.register_error_handler(HTTPException, handle_http_error)


@app.before_request
def make_session_permanent():
    session.permanent = True


@lru_cache
def _file_version(path, _modified):
    """Prüfsumme des Inhalts. Die Änderungszeit allein reicht nicht: Beim Veröffentlichen können
    alle Dateien dieselbe bekommen, dann blieben alte Fassungen ein Jahr im Cache."""
    with open(path, "rb") as file:
        return hashlib.sha256(file.read()).hexdigest()[:12]


@app.url_defaults
def add_static_version(endpoint, values):
    """Hängt eine Prüfsumme an statische URLs, damit Updates trotz Cache ankommen."""
    if endpoint != "static" or not values.get("filename"):
        return
    file_path = safe_join(app.static_folder, values["filename"])
    if file_path and os.path.isfile(file_path):
        values["v"] = _file_version(file_path, os.path.getmtime(file_path))


@app.after_request
def add_security_headers(response):
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; img-src 'self' data: blob:; "
        "style-src 'self' 'unsafe-inline'; script-src 'self'; "
        "object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'"
    )
    if request.path.startswith("/static/"):
        if response.status_code in (200, 206, 304) and request.args.get("v"):
            response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
        else:
            response.headers["Cache-Control"] = "no-cache"
    elif "Cache-Control" not in response.headers:
        # Persönliche Daten nicht in Browser- oder Proxy-Caches ablegen.
        response.headers["Cache-Control"] = "no-store"
    return response


@app.context_processor
def inject_translations():
    return {
        "design_token": design_token,
        "current_lang": get_current_language(),
        "current_theme": get_current_theme(),
        "supported_languages": SUPPORTED_LANGUAGES,
        "supported_themes": SUPPORTED_THEMES,
        "translations_with_prefix": lambda prefix: get_translations_with_prefix(
            prefix, get_current_language()
        ),
        "current_user": get_current_user,
        "car_colors": CAR_COLORS,
        "t": lambda key, **kwargs: get_translation(
            key, get_current_language(), **kwargs
        ),
    }


app.register_blueprint(api_app)
app.register_blueprint(auth_bp)
app.register_blueprint(home_bp)
app.register_blueprint(car_bp)
app.register_blueprint(household_bp)
app.register_blueprint(profile_bp)
app.register_blueprint(legal_bp)
app.register_blueprint(pwa_bp)

with app.app_context():
    ensure_schema()
    db.engine.dispose()


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5002))
    debug = os.environ.get("debug", "False") == "True"
    # Der Werkzeug-Debugger erlaubt Codeausführung und darf nicht im Netzwerk erreichbar sein.
    host = os.environ.get("HOST", "127.0.0.1" if debug else "0.0.0.0")
    app.run(host=host, port=port, debug=debug)
