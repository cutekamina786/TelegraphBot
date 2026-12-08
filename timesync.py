"""
Clock-skew guard for Pyrogram.

Telegram rejects every request whose msg_id (built from the local clock) is too far
from the real time:  "[16] msg_id too low, the client time has to be synchronized"
(client clock behind) / "[17] msg_id too high" (client clock ahead).
On some hosts (e.g. Render) the container clock can drift, which puts the bot in a
crash-restart loop. We can't change the system clock there, so instead we measure the
offset (HTTP "Date" header of a few well known HTTPS hosts) and make Pyrogram build
its msg_ids from the corrected time.

Optional env var:  TIME_OFFSET  -> force the offset (seconds) manually, e.g. 420 or -35
"""
import email.utils
import os
import statistics
import time

import requests

SOURCES = (
    "https://api.telegram.org",
    "https://www.google.com",
    "https://www.cloudflare.com",
)


class _SkewedClock:
    """Works both as `time.time()` (module style) and as `time()` (from time import time)."""

    def __init__(self, offset: float):
        self.offset = offset

    def time(self) -> float:
        return time.time() + self.offset

    __call__ = time


def measure_offset():
    """Returns (real_time - local_time) in seconds, or None if it can't be measured."""
    forced = os.environ.get("TIME_OFFSET")
    if forced:
        try:
            return float(forced)
        except ValueError:
            print(f"[timesync] TIME_OFFSET={forced!r} is not a number, ignoring it.")

    offsets = []
    for url in SOURCES:
        try:
            t0 = time.time()
            response = requests.head(url, timeout=5, allow_redirects=False)
            t1 = time.time()
            date = response.headers.get("Date")
            if not date:
                continue
            server_time = email.utils.parsedate_to_datetime(date).timestamp()
            # The Date header is truncated to whole seconds -> +0.5; compare with the middle of the request.
            offsets.append(server_time + 0.5 - (t0 + t1) / 2)
        except Exception:
            continue
    if not offsets:
        return None
    return statistics.median(offsets)


def sync_clock(threshold: float = 2.0) -> float:
    """Measure the clock skew and (if it matters) make Pyrogram use the corrected time.
    Returns the applied offset in seconds (0.0 if nothing had to be done)."""
    offset = measure_offset()
    if offset is None:
        print("[timesync] Could not measure the clock offset (no network?), continuing without correction.")
        return 0.0
    if abs(offset) < threshold:
        print(f"[timesync] System clock is fine (offset {offset:+.2f}s).")
        return 0.0
    try:
        from pyrogram.session.internals import msg_id as msg_id_module
    except ImportError:
        print("[timesync] Pyrogram's msg_id module was not found, can't apply the correction.")
        return 0.0
    msg_id_module.time = _SkewedClock(offset)
    print(f"[timesync] System clock is off by {offset:+.1f}s -> Pyrogram time corrected.")
    return offset
