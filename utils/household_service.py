"""Zugriffsregeln und Abläufe rund um Haushalte.

Jedes Mitglied darf Autos und den Namen des Haushalts bearbeiten sowie einladen.
Nur der Besitzer darf Mitglieder entfernen und den Haushalt löschen.
"""

import secrets
from time import time

from sqlalchemy.orm import aliased

from constants import INVITE_DAYS
from login import hash_token
from models import cars, db, households, invites, memberships, reservations, users
from utils.formatting import current_minute


def get_membership(user_id, household_id):
    return db.session.query(memberships).filter_by(user_id=user_id, household_id=household_id).first()


def get_memberships(user_id, only_visible=False):
    query = db.session.query(memberships).filter_by(user_id=user_id)
    if only_visible:
        query = query.filter(memberships.visible.is_(True))
    return query.order_by(memberships.joined_at, memberships.household_id).all()


def get_members(household_id):
    return (
        db.session.query(memberships).filter_by(household_id=household_id)
        .order_by(memberships.is_owner.desc(), memberships.joined_at).all()
    )


def get_car(user_id, car_id, lock=False):
    """Auto, sofern die Person zu dessen Haushalt gehört."""
    query = (
        db.session.query(cars)
        .join(memberships, memberships.household_id == cars.household_id)
        .filter(cars.id == car_id, memberships.user_id == user_id)
    )
    if lock:
        query = query.with_for_update(of=cars)
    return query.first()


def get_cars(household_ids):
    return db.session.query(cars).filter(cars.household_id.in_(household_ids)).order_by(cars.id).all()


def can_see_user(viewer_id, user_id):
    """Eigenes Bild oder das einer Person aus einem gemeinsamen Haushalt."""
    if viewer_id == user_id:
        return True
    other = aliased(memberships)
    return db.session.query(memberships.user_id).join(
        other, other.household_id == memberships.household_id
    ).filter(memberships.user_id == viewer_id, other.user_id == user_id).first() is not None


def create_household(user_id, name):
    household = households(name=name)
    db.session.add(household)
    db.session.flush()
    db.session.add(memberships(household_id=household.id, user_id=user_id, is_owner=True))
    db.session.commit()
    return household


def create_invite(household_id):
    db.session.query(invites).filter(invites.expiretime < int(time())).delete()
    raw_token = secrets.token_urlsafe(24)
    db.session.add(invites(
        token=hash_token(raw_token),
        household_id=household_id,
        expiretime=int(time()) + INVITE_DAYS * 24 * 3600,
    ))
    db.session.commit()
    return raw_token


def household_for_invite(raw_token):
    return (
        db.session.query(households).join(invites, invites.household_id == households.id)
        .filter(invites.token == hash_token(raw_token or ""), invites.expiretime > int(time())).first()
    )


def _detach(membership):
    """Löst eine Mitgliedschaft samt offener Reservierungen, ohne zu speichern."""
    household_id, user_id = membership.household_id, membership.user_id
    # Reihenfolge der Sperren: Haushalt zuerst, damit nicht zwei Personen gleichzeitig als Letzte gehen
    db.session.query(households).filter_by(id=household_id).with_for_update().first()
    db.session.refresh(membership)
    household_cars = db.session.query(cars.id).filter_by(household_id=household_id)
    db.session.query(reservations).filter(
        reservations.user_id == user_id,
        reservations.car_id.in_(household_cars.scalar_subquery()),
        reservations.end_at > current_minute(),
    ).delete(synchronize_session=False)
    # Alte Links ungültig machen, sonst könnte die Person sofort wieder beitreten
    db.session.query(invites).filter_by(household_id=household_id).delete()
    was_owner = membership.is_owner
    db.session.delete(membership)
    db.session.flush()

    remaining = get_members(household_id)
    if not remaining:
        db.session.query(households).filter_by(id=household_id).delete()
    elif was_owner:
        remaining[0].is_owner = True


def remove_member(membership):
    _detach(membership)
    db.session.commit()


def delete_account(user_id):
    for membership in get_memberships(user_id):
        _detach(membership)
    db.session.query(users).filter_by(id=user_id).delete()
    db.session.commit()
