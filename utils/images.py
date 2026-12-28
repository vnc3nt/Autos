"""Bilder von Autos und Personen: prüfen, verkleinern und als Data-URL in der Datenbank ablegen.

Render löscht lokale Dateien bei jedem Deploy, deshalb liegen Bilder nicht im Dateisystem.
"""

import base64
import hashlib
import io

from flask import Response, abort, url_for
from PIL import Image, ImageOps

IMAGE_FORMATS = ("PNG", "JPEG", "WEBP")
IMAGE_MAX_PIXELS = 25_000_000  # Schutz vor Dekompressionsbomben
DATA_PREFIX = "data:image/webp;base64,"
CAR_IMAGE_SIZE = 720
USER_IMAGE_SIZE = 384


def store_image(uploaded_file, owner, size):
    """Setzt owner.image und owner.image_key; liefert den Übersetzungsschlüssel des Fehlers oder None."""
    try:
        img = Image.open(uploaded_file.stream, formats=IMAGE_FORMATS)
        if img.width * img.height > IMAGE_MAX_PIXELS:
            return "image.error.pixels"
        # Dreht Handyfotos richtig herum; Metadaten wie der Aufnahmeort werden nicht mitgespeichert
        img = ImageOps.exif_transpose(img).convert("RGBA" if "A" in img.getbands() else "RGB")
        img = ImageOps.fit(img, (min(size, min(img.size)),) * 2)
        buffer = io.BytesIO()
        img.save(buffer, format="WEBP", quality=82, method=6)
    except Exception:
        return "image.error.invalid"

    content = buffer.getvalue()
    owner.image = DATA_PREFIX + base64.b64encode(content).decode("ascii")
    owner.image_key = hashlib.sha256(content).hexdigest()[:16]
    return None


def clear_image(owner):
    owner.image = None
    owner.image_key = None


def image_response(owner):
    if owner is None or not owner.image_key or not owner.image:
        abort(404)
    response = Response(base64.b64decode(owner.image.removeprefix(DATA_PREFIX)), mimetype="image/webp")
    # Die Adresse enthält image_key und ändert sich mit dem Bild
    response.headers["Cache-Control"] = "private, max-age=31536000, immutable"
    return response


def car_image_url(car):
    return url_for("car.car_image", car_id=car.id, v=car.image_key) if car.image_key else None


def user_image_url(user):
    return url_for("profile.user_image", user_id=user.id, v=user.image_key) if user.image_key else None
