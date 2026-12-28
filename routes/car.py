from datetime import timedelta

from flask import Blueprint, redirect, render_template, request, session, url_for

from constants import USERID
from login import validTokenChecker
from utils.formatting import (
    current_minute, day_label, last_day, local_today, parse_date, to_local,
)
from utils.household_service import get_car
from utils.images import car_image_url, image_response, is_cutout, user_image_url
from utils.reservation_service import covers_day, group_by_day, reservations_since
from utils.session_helpers import get_current_language

car_bp = Blueprint('car', __name__)

PAST_DAYS = 30


@car_bp.route('/cars/<int:car_id>')
@validTokenChecker
def car(car_id):
    row = get_car(session[USERID], car_id)
    if row is None:
        return redirect(url_for("home.home"))

    lang, now, today = get_current_language(), current_minute(), local_today()
    day = parse_date(request.args.get("day")) or today

    def view(reservation):
        start, end = to_local(reservation.start_at), to_local(reservation.end_at)
        multi_day = last_day(reservation.end_at) != start.date()
        return {
            "id": reservation.id,
            "user": reservation.user.display_name,
            "avatar": user_image_url(reservation.user),
            "mine": reservation.user_id == session[USERID],
            "running": reservation.start_at <= now < reservation.end_at,
            "highlight": covers_day(reservation, day),
            "from": (day_label(start.date(), lang) + " " if multi_day else "") + start.strftime("%H:%M"),
            "to": (day_label(end.date(), lang) + " " if multi_day else "") + end.strftime("%H:%M"),
            "note": reservation.note,
            "repeats": reservation.series_id is not None,
        }

    rows = reservations_since([row.id], today - timedelta(days=PAST_DAYS))
    current = [r for r in rows if r.end_at > now]
    past = [r for r in rows if r.end_at <= now]
    running = next((r for r in current if r.start_at <= now), None)

    def days(items, first_day):
        return [(day_label(d, lang), [view(r) for r in group]) for d, group in group_by_day(items, first_day)]

    return render_template(
        'car.html', car=row, image_url=car_image_url(row), cutout=is_cutout(row), day=day.isoformat(),
        running=view(running) if running else None,
        upcoming=days(current, today),
        past=days(past, today - timedelta(days=PAST_DAYS))[::-1],
    )


@car_bp.route('/cars/<int:car_id>/image')
@validTokenChecker
def car_image(car_id):
    return image_response(get_car(session[USERID], car_id))
