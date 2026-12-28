from flask import g, request, url_for
from flask_restful import Resource

from api_resources.common import api_login, clean_text, fail, json_payload
from constants import HOUSEHOLD_NAME_MAX, INVITE_DAYS
from models import db
from utils.household_service import (
    create_household, create_invite, get_membership, remove_member,
)


class Households(Resource):
    method_decorators = [api_login]

    def post(self):
        name = clean_text(json_payload().get("name"), HOUSEHOLD_NAME_MAX)
        if name is None:
            return fail("household.error.name")
        household = create_household(g.user_id, name)
        return {"id": household.id, "name": household.name}, 201

    def patch(self, household_id):
        membership = get_membership(g.user_id, household_id)
        if membership is None:
            return fail("household.error.not_found", 404)
        payload = json_payload()
        if "name" in payload:
            name = clean_text(payload["name"], HOUSEHOLD_NAME_MAX)
            if name is None:
                return fail("household.error.name")
            membership.household.name = name
        if "visible" in payload:
            membership.visible = payload["visible"] is True
        db.session.commit()
        return {"name": membership.household.name, "visible": membership.visible}

    def delete(self, household_id):
        membership = get_membership(g.user_id, household_id)
        if membership is None:
            return fail("household.error.not_found", 404)
        if not membership.is_owner:
            return fail("household.error.owner_only", 403)
        db.session.delete(membership.household)
        db.session.commit()
        return {}


class HouseholdInvite(Resource):
    method_decorators = [api_login]

    def post(self, household_id):
        if get_membership(g.user_id, household_id) is None:
            return fail("household.error.not_found", 404)
        raw_token = create_invite(household_id)
        return {
            "url": url_for("household.invite", raw_token=raw_token, _external=True),
            "days": INVITE_DAYS,
        }, 201


class HouseholdMember(Resource):
    method_decorators = [api_login]

    def delete(self, household_id, user_id):
        """Austreten (eigene Mitgliedschaft) oder als Besitzer jemanden entfernen."""
        own = get_membership(g.user_id, household_id)
        target = get_membership(user_id, household_id)
        if own is None or target is None:
            return fail("household.error.not_found", 404)
        if user_id != g.user_id and not own.is_owner:
            return fail("household.error.owner_only", 403)
        remove_member(target)
        return {}
