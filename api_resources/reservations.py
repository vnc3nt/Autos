from uuid import uuid4

from flask import g, request
from flask_restful import Resource

from api_resources.common import api_login, fail, is_storable, json_payload
from constants import NOTE_MAX
from models import db, reservations
from utils.formatting import current_minute, parse_local
from utils.household_service import get_car
from utils.reservation_service import (
    cancel, expand_repeat, get_own_reservation, has_overlap, range_error, release, serialize_reservation,
)


class Reservations(Resource):
    method_decorators = [api_login]

    def post(self):
        payload = json_payload()
        start, end = parse_local(payload.get("start")), parse_local(payload.get("end"))
        error = range_error(start, end)
        if error:
            return fail(error)
        ranges, error = expand_repeat(start, end, payload.get("repeat"))
        if error:
            return fail(error)
        note = payload.get("note") or ""
        if not isinstance(note, str) or len(note.strip()) > NOTE_MAX or not is_storable(note):
            return fail("js.error.note")

        car_id = payload.get("car_id")
        # Sperrt das Auto bis zum Speichern: Zwei gleichzeitige Anfragen können sich nicht überschneiden
        car = get_car(g.user_id, car_id, lock=True) if type(car_id) is int else None
        if car is None:
            return fail("js.error.car_gone", 404)
        if has_overlap(car.id, ranges):
            db.session.rollback()
            return fail("js.error.overlap", 409)

        series_id = uuid4().hex if len(ranges) > 1 else None
        created = [
            reservations(
                car_id=car.id, user_id=g.user_id, start_at=first, end_at=last, note=note.strip(), series_id=series_id,
            )
            for first, last in ranges
        ]
        db.session.add_all(created)
        db.session.commit()
        return {**serialize_reservation(created[0], g.user_id), "count": len(created)}, 201

    def delete(self, reservation_id):
        reservation = get_own_reservation(g.user_id, reservation_id)
        if reservation is None:
            return fail("js.error.reservation_gone", 404)
        cancel(reservation, following=request.args.get("following") == "1")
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
