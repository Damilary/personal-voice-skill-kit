"""Timezone-aware clock and greeting helper (zero external dependencies)."""

from __future__ import annotations

import datetime as dt
import re
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

OFFSET_RE = re.compile(r"^(?:UTC|GMT)([+-])(\d{1,2})(?::?(\d{2}))?$", re.I)


def parse_timezone(tz_spec: str) -> tuple[dt.tzinfo, str]:
    """Resolve a UTC offset string (e.g. 'UTC', 'UTC-5', 'UTC+1') or IANA name."""
    cleaned = tz_spec.strip()
    if not cleaned or cleaned.upper() in {"UTC", "GMT", "Z"}:
        return dt.timezone.utc, "UTC"

    match = OFFSET_RE.match(cleaned)
    if match:
        sign = 1 if match.group(1) == "+" else -1
        hours = int(match.group(2))
        minutes = int(match.group(3) or "0")
        if hours > 14 or minutes >= 60:
            raise ValueError(f"Invalid UTC offset '{tz_spec}'.")
        delta = dt.timedelta(hours=sign * hours, minutes=sign * minutes)
        label = f"UTC{'+' if sign > 0 else '-'}{hours}" + (f":{minutes:02d}" if minutes else "")
        return dt.timezone(delta, name=label), label

    try:
        zone = ZoneInfo(cleaned)
        return zone, cleaned
    except ZoneInfoNotFoundError as exc:
        raise ValueError(
            f"Unknown timezone '{tz_spec}'. Use a fixed offset like 'UTC+1' or 'UTC-5', "
            "or install tzdata to resolve IANA zone names on this platform."
        ) from exc


def get_local_clock(
    tz_spec: str = "UTC",
    now_utc: dt.datetime | None = None,
) -> dict[str, str]:
    """Return local date, time, period, and appropriate greeting for a timezone."""
    tz_info, label = parse_timezone(tz_spec)
    base_utc = now_utc or dt.datetime.now(dt.timezone.utc)
    if base_utc.tzinfo is None:
        base_utc = base_utc.replace(tzinfo=dt.timezone.utc)
    local = base_utc.astimezone(tz_info)

    hour = local.hour
    if 0 <= hour < 12:
        period = "morning"
        greeting = "Good morning"
    elif 12 <= hour < 17:
        period = "afternoon"
        greeting = "Good afternoon"
    else:
        period = "evening"
        greeting = "Good evening"

    return {
        "timezone": label,
        "iso": local.isoformat(timespec="seconds"),
        "date": local.strftime("%Y-%m-%d"),
        "day": local.strftime("%A"),
        "time_24h": local.strftime("%H:%M"),
        "time_12h": local.strftime("%I:%M %p").lstrip("0"),
        "period": period,
        "recommended_greeting": greeting,
    }
