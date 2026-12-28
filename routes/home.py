from flask import Blueprint, render_template, session

from api_resources.state import build_state
from constants import USERID
from login import validTokenChecker

home_bp = Blueprint('home', __name__)


@home_bp.route('/home')
@validTokenChecker
def home():
    return render_template('home.html', state=build_state(session[USERID]))
