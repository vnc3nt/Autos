"""Regeln für Reservierungen. Zeiten werden minutengenau gespeichert, das Ende zählt nicht mehr dazu."""

from datetime import timedelta

from constants import RESERVATION_KEEP_DAYS
from models import db, reservations
from utils.formatting import (
    current_minute, day_start, last_day, local_iso, local_today, parse_date, parse_local, to_local,
)
from utils.images import user_image_url

MAX_DURATION = timedelta(days=90)
MAX_ADVANCE = timedelta(days=730)
MAX_BACKDATE = timedelta(days=1)  # "Ich bin schon losgefahren"
MAX_REPEATS = 120  # Termine je Serie; auch in home.js
MAX_INTERVAL = 30
UNIT_DAYS = {"day": 1, "week": 7}

_last_cleanup = None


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
        "repeats": reservation.series_id is not None,
    }


def reservations_since(car_ids, day):
    """Alle Reservierungen, die am Tag day oder später enden."""
    return (
        db.session.query(reservations)
        .filter(reservations.car_id.in_(car_ids), reservations.end_at > day_start(day))
        .order_by(reservations.start_at).all()
    )


def delete_old_reservations():
    """Löscht Reservierungen, deren Aufbewahrungsfrist abgelaufen ist; je Prozess höchstens einmal am Tag."""
    global _last_cleanup
    today = local_today()
    if _last_cleanup == today:
        return
    db.session.query(reservations).filter(
        reservations.end_at < current_minute() - timedelta(days=RESERVATION_KEEP_DAYS)
    ).delete(synchronize_session=False)
    db.session.commit()
    _last_cleanup = today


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


def expand_repeat(start, end, repeat):
    """Alle Termine einer Wiederholung als ([(Start, Ende), ...], Fehler).

    repeat: {"every": 2, "unit": "day" | "week", "until": "YYYY-MM-DD"}; until ist der letzte mögliche Starttag.
    Die Uhrzeit bleibt auch über die Zeitumstellung hinweg gleich.
    """
    if repeat is None:
        return [(start, end)], None
    if not isinstance(repeat, dict):
        return [], "js.error.repeat"
    every, unit, until = repeat.get("every"), repeat.get("unit"), parse_date(repeat.get("until"))
    if type(every) is not int or not 1 <= every <= MAX_INTERVAL or unit not in ("day", "week") or until is None:
        return [], "js.error.repeat"
    first, last = to_local(start).replace(tzinfo=None), to_local(end).replace(tzinfo=None)
    if until < first.date():
        return [], "js.error.repeat"

    step = timedelta(days=every * UNIT_DAYS[unit])
    count = (until - first.date()) // step + 1
    if count > MAX_REPEATS:
        return [], "js.error.repeat_many"
    ranges = [
        tuple(parse_local((moment + index * step).strftime("%Y-%m-%dT%H:%M")) for moment in (first, last))
        for index in range(count)
    ]
    for following in ranges:
        error = range_error(*following)
        if error:
            return [], error
    if any(following[0] < previous[1] for previous, following in zip(ranges, ranges[1:])):
        return [], "js.error.repeat_overlap"
    return ranges, None


def has_overlap(car_id, ranges):
    """Ob einer der zeitlich sortierten Termine auf eine vorhandene Reservierung trifft."""
    booked = db.session.query(reservations.start_at, reservations.end_at).filter(
        reservations.car_id == car_id,
        reservations.start_at < ranges[-1][1],
        reservations.end_at > ranges[0][0],
    ).all()
    return any(row.start_at < end and row.end_at > start for row in booked for start, end in ranges)


def get_own_reservation(user_id, reservation_id):
    return db.session.query(reservations).filter_by(id=reservation_id, user_id=user_id).first()


def cancel(reservation, following=False):
    """Storniert einen Termin, mit following auch alle späteren derselben Serie."""
    if following and reservation.series_id:
        db.session.query(reservations).filter(
            reservations.series_id == reservation.series_id,
            reservations.user_id == reservation.user_id,
            reservations.start_at >= reservation.start_at,
        ).delete(synchronize_session=False)
    else:
        db.session.delete(reservation)
    db.session.commit()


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
