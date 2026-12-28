import os
from flask import request
from flask_wtf.csrf import CSRFProtect
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address

csrf = CSRFProtect()


def client_address():
    """IP-Adresse der Person. Vor Render steht Cloudflare: remote_addr wäre dort dessen Server,
    und alle, die über denselben Server kommen, würden sich die Limits teilen."""
    if os.environ.get("RENDER"):  # setzt Render selbst; anderswo könnte jeder den Header fälschen
        return request.headers.get("CF-Connecting-IP") or get_remote_address()
    return get_remote_address()


# Großzügiger als bei Arbeitszeiten: Ein ganzer Haushalt teilt sich oft eine IP-Adresse,
# und die geöffnete App gleicht die Belegung regelmäßig ab.
limiter = Limiter(
    client_address,
    default_limits=["20000 per day", "3000 per hour"],
    storage_uri=os.environ.get("REDIS_URL", "memory://"),
)
