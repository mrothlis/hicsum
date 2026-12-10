"""Rotating check-in codes.

A code is computed, not stored: an HMAC of the meeting's random secret (made
fresh each time check-in opens), the site's secret key and the current time
window. Any server can check a code, so the site can run as one copy or
several behind a load balancer. The code from the window just before is also
accepted, so a student typing as the code changes still gets in.

Codes use letters and digits that are hard to confuse: no 0, 1, I, L or O.
"""

from __future__ import annotations

import hashlib
import hmac
import time

from django.conf import settings

ALPHABET = "23456789ABCDEFGHJKMNPQRSTUVWXYZ"
LENGTH = 6


def window(now: float | None = None) -> int:
    return int((now if now is not None else time.time()) // settings.CHECKIN_CODE_SECONDS)


def seconds_left(now: float | None = None) -> int:
    now = now if now is not None else time.time()
    step = settings.CHECKIN_CODE_SECONDS
    return int(step - (now % step)) or step


def code_for(meeting, win: int) -> str:
    key = (settings.SECRET_KEY + meeting.checkin_secret).encode()
    digest = hmac.new(key, f"{meeting.pk}:{win}".encode(), hashlib.sha256).digest()
    number = int.from_bytes(digest[:8], "big")
    chars = []
    for _ in range(LENGTH):
        number, index = divmod(number, len(ALPHABET))
        chars.append(ALPHABET[index])
    return "".join(chars)


def current_code(meeting, now: float | None = None) -> str:
    return code_for(meeting, window(now))


def clean(code: str) -> str:
    return "".join(c for c in (code or "").upper() if c.isalnum())


def verify(meeting, code: str, now: float | None = None) -> bool:
    if not meeting.checkin_secret:
        return False
    typed = clean(code)
    win = window(now)
    return any(hmac.compare_digest(code_for(meeting, w), typed) for w in (win, win - 1))
