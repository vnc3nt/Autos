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
CUTOUT_PREFIX = "cut-"  # so beginnt image_key bei freigestellten Bildern
CUTOUT_MIN_SHARE = 0.01  # ab diesem Anteil durchsichtiger Pixel; auch in common.js


def _crop_cutout(img):
    """Freigestelltes Bild ohne leeren Rand oder None, wenn es einen Hintergrund hat."""
    if not img.has_transparency_data:
        return None
    img = img.convert("RGBA")
    visible = img.getchannel("A").point(lambda alpha: 255 if alpha >= 16 else 0)
    box = visible.getbbox()
    if box is None or visible.histogram()[0] < CUTOUT_MIN_SHARE * img.width * img.height:
        return None
    return img.crop(box)


def store_image(uploaded_file, owner, size, allow_cutout=False):
    """Setzt owner.image und owner.image_key; liefert den Übersetzungsschlüssel des Fehlers oder None.

    Bilder werden quadratisch zugeschnitten. Mit allow_cutout behalten freigestellte ihre Form und Transparenz.
    """
    try:
        img = Image.open(uploaded_file.stream, formats=IMAGE_FORMATS)
        if img.width * img.height > IMAGE_MAX_PIXELS:
            return "image.error.pixels"
        # Dreht Handyfotos richtig herum; Metadaten wie der Aufnahmeort werden nicht mitgespeichert
        img = ImageOps.exif_transpose(img)
        cutout = _crop_cutout(img) if allow_cutout else None
        if cutout:
            img = cutout
            img.thumbnail((size, size))
        else:
            # Durchsichtige Stellen werden weiß
            img = Image.alpha_composite(Image.new("RGBA", img.size, "white"), img.convert("RGBA")).convert("RGB")
            img = ImageOps.fit(img, (min(size, min(img.size)),) * 2)
        buffer = io.BytesIO()
        img.save(buffer, format="WEBP", quality=82, method=6)
    except Exception:
        return "image.error.invalid"

    content = buffer.getvalue()
    owner.image = DATA_PREFIX + base64.b64encode(content).decode("ascii")
    owner.image_key = ((CUTOUT_PREFIX if cutout else "") + hashlib.sha256(content).hexdigest())[:16]
    return None


def clear_image(owner):
    owner.image = None
    owner.image_key = None


def is_cutout(owner):
    return bool(owner.image_key) and owner.image_key.startswith(CUTOUT_PREFIX)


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
