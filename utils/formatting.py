import os
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from translations import get_translation, get_weekday_name

TIMEZONE_NAME = os.environ.get("APP_TIMEZONE", "Europe/Berlin")
APP_TIMEZONE = ZoneInfo(TIMEZONE_NAME)


def local_now():
    """Aktuelle Zeit in der App-Zeitzone (der Server läuft oft in UTC)."""
    return datetime.now(APP_TIMEZONE)


def local_today():
    return local_now().date()


def current_minute():
    """Jetzt, auf die Minute abgerundet: So genau werden Reservierungen gespeichert."""
    return datetime.now(timezone.utc).replace(second=0, microsecond=0)


def to_local(moment):
    return moment.astimezone(APP_TIMEZONE)


def local_iso(moment):
    """Uhrzeit der App-Zeitzone als 'YYYY-MM-DDTHH:MM', das Format der JavaScript-Seite."""
    return to_local(moment).strftime("%Y-%m-%dT%H:%M")


def parse_local(value):
    """Gegenstück zu local_iso; liefert UTC oder None bei ungültiger Eingabe."""
    try:
        moment = datetime.strptime(value, "%Y-%m-%dT%H:%M")
        return moment.replace(tzinfo=APP_TIMEZONE).astimezone(timezone.utc)
    except (TypeError, ValueError, OverflowError):
        return None


def parse_date(value):
    try:
        return date.fromisoformat(value)
    except (TypeError, ValueError):
        return None


def day_start(day):
    """Beginn eines Tages der App-Zeitzone."""
    return datetime(day.year, day.month, day.day, tzinfo=APP_TIMEZONE)


def last_day(end):
    """Letzter belegter Tag; ein Ende um 0:00 Uhr zählt noch zum Vortag."""
    return to_local(end - timedelta(minutes=1)).date()


def day_label(day, lang):
    """'Heute', 'Morgen' oder 'Mi, 30.12.' (mit Jahr, wenn es nicht das aktuelle ist)."""
    today = local_today()
    offset = (day - today).days
    if offset in (-1, 0, 1):
        return get_translation({-1: "js.yesterday", 0: "js.today", 1: "js.tomorrow"}[offset], lang)
    pattern = "%d.%m." if lang == "de" else "%d/%m"
    if day.year != today.year:
        pattern = "%d.%m.%Y" if lang == "de" else "%d/%m/%Y"
    return f"{get_weekday_name(day.weekday(), lang)}, {day.strftime(pattern)}"
