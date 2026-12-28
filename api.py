from flask import Blueprint
from api_resources import (
    Apicheck,
    Cars,
    CheckExistence,
    HouseholdInvite,
    HouseholdMember,
    Households,
    ReservationRelease,
    Reservations,
    State,
)
from utils.errors import LocalizedApi

app = Blueprint("api", __name__, url_prefix="/api")
api = LocalizedApi(app)

api.add_resource(Apicheck, "/")
api.add_resource(CheckExistence, "/check-existence")
api.add_resource(State, "/state")
api.add_resource(Households, "/households", methods=["POST"])
api.add_resource(
    Households, "/households/<int:household_id>",
    endpoint="household_item", methods=["PATCH", "DELETE"],
)
api.add_resource(HouseholdInvite, "/households/<int:household_id>/invite")
api.add_resource(HouseholdMember, "/households/<int:household_id>/members/<int:user_id>")
api.add_resource(Cars, "/cars", methods=["POST"])
api.add_resource(Cars, "/cars/<int:car_id>", endpoint="car_item", methods=["PATCH", "DELETE"])
api.add_resource(Reservations, "/reservations", methods=["POST"])
api.add_resource(
    Reservations, "/reservations/<int:reservation_id>",
    endpoint="reservation_item", methods=["DELETE"],
)
api.add_resource(ReservationRelease, "/reservations/<int:reservation_id>/release")
