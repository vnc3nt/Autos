from flask import g, request
from flask_restful import Resource

from api_resources.common import api_login, clean_text, fail
from constants import CAR_NAME_MAX, COLOR_REGEX
from models import cars, db
from utils.household_service import get_car, get_membership
from utils.images import CAR_IMAGE_SIZE, clear_image, store_image


class Cars(Resource):
    """Erwartet Formulardaten, damit ein Bild mitgeschickt werden kann."""
    method_decorators = [api_login]

    def post(self):
        household_id = request.form.get("household_id", type=int)
        if household_id is None or get_membership(g.user_id, household_id) is None:
            return fail("household.error.not_found", 404)
        car = cars(household_id=household_id, fuel_low=False)
        error = self._apply(car, required=True)
        if error:
            return fail(error)
        db.session.add(car)
        db.session.commit()
        return {"id": car.id}, 201

    def patch(self, car_id):
        car = get_car(g.user_id, car_id)
        if car is None:
            return fail("js.error.car_gone", 404)
        error = self._apply(car)
        if error:
            db.session.rollback()
            return fail(error)
        db.session.commit()
        return {"id": car.id, "fuel_low": car.fuel_low}

    def delete(self, car_id):
        car = get_car(g.user_id, car_id)
        if car is None:
            return fail("js.error.car_gone", 404)
        db.session.query(cars).filter_by(id=car.id).delete()
        db.session.commit()
        return {}

    @staticmethod
    def _apply(car, required=False):
        form = request.form
        if required or "name" in form:
            name = clean_text(form.get("name"), CAR_NAME_MAX)
            if name is None:
                return "car.error.name"
            car.name = name
        if required or "color" in form:
            if not COLOR_REGEX.fullmatch(form.get("color") or ""):
                return "car.error.color"
            car.color = form["color"].lower()
        if "fuel_low" in form:
            car.fuel_low = form["fuel_low"] == "true"
        if form.get("remove_image") == "true":
            clear_image(car)
        uploaded_file = request.files.get("image")
        if uploaded_file and uploaded_file.filename:
            return store_image(uploaded_file, car, CAR_IMAGE_SIZE, allow_cutout=True)
        return None
