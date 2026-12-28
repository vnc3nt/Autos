import os
from flask_wtf.csrf import CSRFProtect
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address

csrf = CSRFProtect()
# Großzügiger als bei Arbeitszeiten: Ein ganzer Haushalt teilt sich oft eine IP-Adresse,
# und die geöffnete App gleicht die Belegung regelmäßig ab.
limiter = Limiter(
    get_remote_address,
    default_limits=["20000 per day", "3000 per hour"],
    storage_uri=os.environ.get("REDIS_URL", "memory://"),
)
