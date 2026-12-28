from flask import Blueprint, redirect, render_template, session, url_for
from sqlalchemy.exc import IntegrityError

from constants import PENDING_INVITE, USERID
from extensions import limiter
from login import _get_valid_token, validTokenChecker
from models import db, memberships
from utils.household_service import (
    get_cars, get_members, get_membership, household_for_invite,
)
from utils.images import car_image_url, is_cutout, user_image_url

household_bp = Blueprint('household', __name__)


@household_bp.route('/households/<int:household_id>')
@validTokenChecker
def household(household_id):
    membership = get_membership(session[USERID], household_id)
    if membership is None:
        return redirect(url_for("profile.profile"))
    return render_template(
        'household.html', household=membership.household, membership=membership,
        cars=[
            {
                "id": car.id, "name": car.name, "color": car.color,
                "image": car_image_url(car), "cutout": is_cutout(car),
            }
            for car in get_cars([household_id])
        ],
        members=[
            {"id": m.user_id, "name": m.user.display_name, "image": user_image_url(m.user), "is_owner": m.is_owner}
            for m in get_members(household_id)
        ],
    )


@household_bp.route('/invite/<raw_token>')
@limiter.limit("30 per minute")
def invite(raw_token):
    if not _get_valid_token():
        if household_for_invite(raw_token) is None:
            return render_template('invite.html', household=None), 404
        session[PENDING_INVITE] = raw_token
        return redirect(url_for("auth.login"))

    target = household_for_invite(raw_token)
    if target is None:
        return render_template('invite.html', household=None), 404
    if get_membership(session[USERID], target.id):
        return redirect(url_for("home.home"))
    return render_template(
        'invite.html', household=target, raw_token=raw_token,
        members=[m.user.display_name for m in get_members(target.id)],
    )


@household_bp.route('/invite/<raw_token>', methods=['POST'])
@limiter.limit("30 per minute")
@validTokenChecker
def join(raw_token):
    target = household_for_invite(raw_token)
    if target is None:
        return render_template('invite.html', household=None), 404
    if get_membership(session[USERID], target.id) is None:
        db.session.add(memberships(household_id=target.id, user_id=session[USERID]))
        try:
            db.session.commit()
        except IntegrityError:  # doppelt getippt
            db.session.rollback()
    return redirect(url_for("home.home"))
