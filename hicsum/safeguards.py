"""Optional check-in safeguards: one check-in per device, and a location check.

Both are off unless the instructor turns them on for a section, and the
location check also needs CHECKIN_LOCATION_ALLOWED=true for the whole site.

What is kept, on purpose, is as little as possible:

* One per device: a random value in a browser cookie. The server keeps only a
  hash of it, for each class meeting, and deletes those rows when check-in
  closes. It is not a device fingerprint; a private browser window gets a new
  cookie, so this slows proxy check-in down rather than preventing it.
* Location: the student's browser sends its position with the check-in. The
  server compares it with the classroom spot the instructor set and keeps only
  pass or fail on the mark. The position itself is never stored or logged.
"""

from __future__ import annotations

import hashlib
import math
import re
import secrets

from django.conf import settings

DEVICE_COOKIE = "hicsum_device"
DEVICE_COOKIE_DAYS = 180
_TOKEN = re.compile(r"^[0-9a-f]{64}$")
EARTH_RADIUS_M = 6_371_000
MAX_ACCURACY_M = 1000


def device_token(request) -> str | None:
    value = request.COOKIES.get(DEVICE_COOKIE, "")
    return value if _TOKEN.match(value) else None


def new_device_token() -> str:
    return secrets.token_hex(32)


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def set_device_cookie(response, token: str) -> None:
    response.set_cookie(
        DEVICE_COOKIE,
        token,
        max_age=DEVICE_COOKIE_DAYS * 24 * 3600,
        secure=settings.SESSION_COOKIE_SECURE,
        httponly=True,
        samesite="Lax",
    )


def location_active(section) -> bool:
    return bool(
        settings.CHECKIN_LOCATION_ALLOWED
        and section.location_check
        and section.location_latitude is not None
        and section.location_longitude is not None
    )


def distance_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance in metres (haversine)."""
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * EARTH_RADIUS_M * math.asin(math.sqrt(a))


def location_result(section, data) -> bool | None:
    """True or False for a section with the location check on; None when it's off.

    A missing or unreadable position is a fail, which sends the check-in to the
    instructor to confirm rather than refusing it. The phone's own accuracy
    estimate gives some leeway, up to the allowed distance again.
    """
    if not location_active(section):
        return None
    try:
        lat = float(data.get("latitude", ""))
        lon = float(data.get("longitude", ""))
        accuracy = float(data.get("accuracy", "0") or 0)
    except (TypeError, ValueError):
        return False
    if not (-90 <= lat <= 90 and -180 <= lon <= 180) or math.isnan(accuracy):
        return False
    radius = section.location_radius_m
    leeway = min(max(accuracy, 0), MAX_ACCURACY_M, radius)
    away = distance_m(lat, lon, float(section.location_latitude), float(section.location_longitude))
    return away - leeway <= radius
