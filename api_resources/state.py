from datetime import timedelta

from flask import g, request
from flask_restful import Resource

from api_resources.common import api_login, fail
from utils.formatting import TIMEZONE_NAME, local_today, parse_date
from utils.household_service import get_cars, get_memberships
from utils.images import car_image_url, is_cutout
from utils.reservation_service import delete_old_reservations, reservations_since, serialize_reservation

HISTORY = timedelta(days=31)


def build_state(user_id, day=None):
    """Alles für die Hauptansicht: sichtbare Haushalte, Autos und Reservierungen ab 31 Tagen vor day."""
    try:
        since = min(day or local_today(), local_today()) - HISTORY
    except OverflowError:
        since = local_today() - HISTORY
    all_memberships = get_memberships(user_id)
    visible = [m.household for m in all_memberships if m.visible]
    car_rows = get_cars([household.id for household in visible])
    return {
        "timezone": TIMEZONE_NAME,
        "since": since.isoformat(),
        "has_households": bool(all_memberships),
        "households": [
            {
                "id": household.id,
                "name": household.name,
                "cars": [
                    {
                        "id": car.id,
                        "name": car.name,
                        "color": car.color,
                        "image": car_image_url(car),
                        "cutout": is_cutout(car),
                        "fuel_low": car.fuel_low,
                    }
                    for car in car_rows if car.household_id == household.id
                ],
            }
            for household in visible
        ],
        "reservations": [
            serialize_reservation(row, user_id)
            for row in reservations_since([car.id for car in car_rows], since)
        ],
    }


class State(Resource):
    method_decorators = [api_login]

    def get(self):
        day = parse_date(request.args.get("day"))
        if request.args.get("day") and day is None:
            return fail("js.error.time")
        delete_old_reservations()
        return build_state(g.user_id, day)
