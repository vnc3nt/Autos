from flask import Blueprint, render_template

from login import _get_valid_token
from utils.session_helpers import get_current_language

legal_bp = Blueprint("legal", __name__)


def _legal_page(name, title_key):
    # Texte liegen unter templates/legal/<name>_<sprache>.html
    return render_template(
        "legal.html", title_key=title_key,
        document=f"legal/{name}_{get_current_language()}.html",
        is_authenticated=_get_valid_token() is not None,
    )


@legal_bp.route("/impressum")
def impressum():
    return _legal_page("impressum", "menu.impressum")


@legal_bp.route("/datenschutz")
def datenschutz():
    return _legal_page("datenschutz", "menu.dpa")


@legal_bp.route("/agb")
def agb():
    return _legal_page("agb", "menu.agb")
