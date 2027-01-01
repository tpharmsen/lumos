"""Sunrise and sunset times, from the standard sunrise equation (accurate to a few minutes)."""

import math
from datetime import UTC, date, datetime, timedelta

# The sun's centre is this far below the horizon when its top edge appears.
HORIZON_DEGREES = -0.833
_J2000 = datetime(2000, 1, 1, 12, tzinfo=UTC)


def sun_time(day: date, latitude: float, longitude: float, *, rising: bool) -> datetime | None:
    """Sunrise or sunset in UTC, or None if the sun does not cross the horizon that day."""
    # Mean solar noon at this longitude, in days since J2000.
    noon = (day - _J2000.date()).days - longitude / 360
    anomaly = math.radians((357.5291 + 0.98560028 * noon) % 360)
    centre = (
        1.9148 * math.sin(anomaly) + 0.0200 * math.sin(2 * anomaly) + 0.0003 * math.sin(3 * anomaly)
    )
    ecliptic = math.radians((math.degrees(anomaly) + centre + 180 + 102.9372) % 360)
    transit = noon + 0.0053 * math.sin(anomaly) - 0.0069 * math.sin(2 * ecliptic)
    declination = math.asin(math.sin(ecliptic) * math.sin(math.radians(23.4397)))
    phi = math.radians(latitude)
    cos_hour = (math.sin(math.radians(HORIZON_DEGREES)) - math.sin(phi) * math.sin(declination)) / (
        math.cos(phi) * math.cos(declination)
    )
    if not -1 <= cos_hour <= 1:
        return None
    half_day = math.acos(cos_hour) / (2 * math.pi)
    return _J2000 + timedelta(days=transit - half_day if rising else transit + half_day)
