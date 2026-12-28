from flask import g, request
from flask_restful import Resource

from api_resources.common import api_login, fail, json_payload
from constants import NOTE_MAX
from models import db, reservations
from utils.formatting import current_minute, parse_local
from utils.household_service import get_car
from utils.reservation_service import (
    get_own_reservation, has_overlap, range_error, release, serialize_reservation,
)


class Reservations(Resource):
    method_decorators = [api_login]

    def post(self):
        payload = json_payload()
        start, end = parse_local(payload.get("start")), parse_local(payload.get("end"))
        error = range_error(start, end)
        if error:
            return fail(error)
        note = payload.get("note") or ""
        if not isinstance(note, str) or len(note.strip()) > NOTE_MAX:
            return fail("js.error.note")

        car_id = payload.get("car_id")
        # Sperrt das Auto bis zum Speichern: Zwei gleichzeitige Anfragen können sich nicht überschneiden
        car = get_car(g.user_id, car_id, lock=True) if isinstance(car_id, int) else None
        if car is None:
            return fail("js.error.car_gone", 404)
        if has_overlap(car.id, start, end):
            db.session.rollback()
            return fail("js.error.overlap", 409)

        reservation = reservations(
            car_id=car.id, user_id=g.user_id, start_at=start, end_at=end, note=note.strip(),
        )
        db.session.add(reservation)
        db.session.commit()
        return serialize_reservation(reservation, g.user_id), 201

    def delete(self, reservation_id):
        reservation = get_own_reservation(g.user_id, reservation_id)
        if reservation is None:
            return fail("js.error.reservation_gone", 404)
        db.session.delete(reservation)
        db.session.commit()
        return {}


class ReservationRelease(Resource):
    method_decorators = [api_login]

    def post(self, reservation_id):
        reservation = get_own_reservation(g.user_id, reservation_id)
        now = current_minute()
        if reservation is None or reservation.end_at <= now:
            return fail("js.error.reservation_gone", 404)
        if reservation.start_at > now:
            return fail("js.error.not_running", 409)
        release(reservation)
        return {}
