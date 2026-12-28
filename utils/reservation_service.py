"""Regeln für Reservierungen. Zeiten werden minutengenau gespeichert, das Ende zählt nicht mehr dazu."""

from datetime import timedelta

from models import db, reservations
from utils.formatting import current_minute, day_start, last_day, local_iso, to_local
from utils.images import user_image_url

MAX_DURATION = timedelta(days=90)
MAX_ADVANCE = timedelta(days=730)
MAX_BACKDATE = timedelta(days=1)  # "Ich bin schon losgefahren"


def serialize_reservation(reservation, user_id):
    return {
        "id": reservation.id,
        "car_id": reservation.car_id,
        "user": reservation.user.display_name,
        "avatar": user_image_url(reservation.user),
        "mine": reservation.user_id == user_id,
        "start": local_iso(reservation.start_at),
        "end": local_iso(reservation.end_at),
        "note": reservation.note,
    }


def reservations_since(car_ids, day):
    """Alle Reservierungen, die am Tag day oder später enden."""
    return (
        db.session.query(reservations)
        .filter(reservations.car_id.in_(car_ids), reservations.end_at > day_start(day))
        .order_by(reservations.start_at).all()
    )


def range_error(start, end):
    now = current_minute()
    if start is None or end is None:
        return "js.error.time"
    if end <= start:
        return "js.error.range"
    if end <= now:
        return "js.error.past"
    if start < now - MAX_BACKDATE:
        return "js.error.backdate"
    if start > now + MAX_ADVANCE or end - start > MAX_DURATION:
        return "js.error.too_long"
    return None


def has_overlap(car_id, start, end):
    return db.session.query(reservations.id).filter(
        reservations.car_id == car_id,
        reservations.start_at < end,
        reservations.end_at > start,
    ).first() is not None


def get_own_reservation(user_id, reservation_id):
    return db.session.query(reservations).filter_by(id=reservation_id, user_id=user_id).first()


def release(reservation):
    """Beendet eine laufende Reservierung jetzt; das Auto ist sofort wieder buchbar."""
    now = current_minute()
    if reservation.start_at >= now:
        db.session.delete(reservation)  # in derselben Minute begonnen: Es bleibt keine Zeit übrig
    else:
        reservation.end_at = min(reservation.end_at, now)
    db.session.commit()


def group_by_day(rows, first_day):
    """[(Tag, [Reservierung, ...]), ...]; mehrtägige stehen am ersten Tag ab first_day."""
    grouped = {}
    for row in rows:
        grouped.setdefault(max(to_local(row.start_at).date(), first_day), []).append(row)
    return sorted(grouped.items())


def covers_day(row, day):
    return to_local(row.start_at).date() <= day <= last_day(row.end_at)
