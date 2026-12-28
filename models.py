from time import time

from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import ForeignKey, func
from sqlalchemy.orm import deferred, relationship

from constants import (
    CAR_NAME_MAX, DISPLAY_NAME_MAX, HOUSEHOLD_NAME_MAX, NOTE_MAX, SCHEMA,
)

EXPIRE_TIME = 3600 * 24 * 30  # So lange bleibt man ohne Nutzung der App angemeldet

db = SQLAlchemy()


def update_expire_time():
    return int(time()) + EXPIRE_TIME  # in Sekunden


def _fk(target, **kwargs):
    return ForeignKey(f"{SCHEMA}.{target}", ondelete="CASCADE", **kwargs)


class users(db.Model):
    __table_args__ = {"schema": SCHEMA}
    id = db.Column(db.BIGINT, primary_key=True, autoincrement=True, nullable=False)
    username = db.Column(db.String(30), unique=True, nullable=False)
    password = db.Column(db.String(255), nullable=False)
    display_name = db.Column(db.String(DISPLAY_NAME_MAX), nullable=False)
    # Data-URL; image_key ändert sich mit jedem Bild und zeigt an, ob eines vorhanden ist
    image = deferred(db.Column(db.Text, nullable=True))
    image_key = db.Column(db.String(16), nullable=True)
    language = db.Column(db.String(10), nullable=False, default="de")
    theme = db.Column(db.String(10), nullable=False, default="auto")


class token(db.Model):
    __table_args__ = {"schema": SCHEMA}
    token = db.Column(db.String(128), primary_key=True, nullable=False)
    userid = db.Column(db.BIGINT, _fk("users.id"), nullable=False, index=True)
    expiretime = db.Column(db.BIGINT, nullable=False, default=update_expire_time)


class households(db.Model):
    __table_args__ = {"schema": SCHEMA}
    id = db.Column(db.BIGINT, primary_key=True, autoincrement=True, nullable=False)
    name = db.Column(db.String(HOUSEHOLD_NAME_MAX), nullable=False)


class memberships(db.Model):
    """Wer zu welchem Haushalt gehört. visible gilt nur für die Ansicht dieser Person."""
    __table_args__ = {"schema": SCHEMA}
    household_id = db.Column(db.BIGINT, _fk("households.id"), primary_key=True)
    user_id = db.Column(db.BIGINT, _fk("users.id"), primary_key=True, index=True)
    is_owner = db.Column(db.Boolean, nullable=False, default=False)
    visible = db.Column(db.Boolean, nullable=False, default=True)
    joined_at = db.Column(db.DateTime(timezone=True), nullable=False, server_default=func.now())

    household = relationship("households", lazy="joined")
    user = relationship("users")


class invites(db.Model):
    """Einladungslink zu einem Haushalt; gespeichert wird nur der Hash des Links."""
    __table_args__ = {"schema": SCHEMA}
    token = db.Column(db.String(64), primary_key=True, nullable=False)
    household_id = db.Column(db.BIGINT, _fk("households.id"), nullable=False, index=True)
    expiretime = db.Column(db.BIGINT, nullable=False)


class cars(db.Model):
    __table_args__ = {"schema": SCHEMA}
    id = db.Column(db.BIGINT, primary_key=True, autoincrement=True, nullable=False)
    household_id = db.Column(db.BIGINT, _fk("households.id"), nullable=False, index=True)
    name = db.Column(db.String(CAR_NAME_MAX), nullable=False)
    color = db.Column(db.String(7), nullable=False)
    image = deferred(db.Column(db.Text, nullable=True))
    image_key = db.Column(db.String(16), nullable=True)
    fuel_low = db.Column(db.Boolean, nullable=False, default=False)

    household = relationship("households")


class reservations(db.Model):
    __table_args__ = (
        db.CheckConstraint("end_at > start_at", name="ck_reservations_range"),
        db.Index("ix_reservations_car_end", "car_id", "end_at"),
        {"schema": SCHEMA},
    )
    id = db.Column(db.BIGINT, primary_key=True, autoincrement=True, nullable=False)
    car_id = db.Column(db.BIGINT, _fk("cars.id"), nullable=False)
    user_id = db.Column(db.BIGINT, _fk("users.id"), nullable=False, index=True)
    start_at = db.Column(db.DateTime(timezone=True), nullable=False)
    end_at = db.Column(db.DateTime(timezone=True), nullable=False)
    note = db.Column(db.String(NOTE_MAX), nullable=False, default="")
    series_id = db.Column(db.String(32))  # gleich bei allen Terminen einer Wiederholung

    user = relationship("users", lazy="joined")
    car = relationship("cars")
