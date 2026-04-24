from __future__ import annotations

import datetime
import math

EARTH_RADIUS_NM = 3440.065


def normalize_heading(deg: float) -> float:
    return deg % 360.0


def deg2rad(deg: float) -> float:
    return math.radians(deg)


def rad2deg(rad: float) -> float:
    return math.degrees(rad)


def angular_distance_rad(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    d_lat = lat2 - lat1
    d_lon = lon2 - lon1
    a = (
        math.sin(d_lat / 2) ** 2
        + math.cos(lat1) * math.cos(lat2) * math.sin(d_lon / 2) ** 2
    )
    a = max(0.0, min(1.0, a))
    return 2 * math.asin(math.sqrt(a))


def great_circle_distance_nm(lat1_deg: float, lon1_deg: float, lat2_deg: float, lon2_deg: float) -> float:
    lat1 = deg2rad(lat1_deg)
    lon1 = deg2rad(lon1_deg)
    lat2 = deg2rad(lat2_deg)
    lon2 = deg2rad(lon2_deg)
    return EARTH_RADIUS_NM * angular_distance_rad(lat1, lon1, lat2, lon2)


def initial_true_course_deg(lat1_deg: float, lon1_deg: float, lat2_deg: float, lon2_deg: float) -> float:
    lat1 = deg2rad(lat1_deg)
    lat2 = deg2rad(lat2_deg)
    d_lon = deg2rad(lon2_deg - lon1_deg)

    y = math.sin(d_lon) * math.cos(lat2)
    x = math.cos(lat1) * math.sin(lat2) - math.sin(lat1) * math.cos(lat2) * math.cos(d_lon)
    return normalize_heading(rad2deg(math.atan2(y, x)))


def route_midpoint(lat_degs: list[float], lon_degs: list[float]) -> tuple[float, float]:
    """Return the simple centroid of a list of lat/lon points (degrees)."""
    return sum(lat_degs) / len(lat_degs), sum(lon_degs) / len(lon_degs)


def magnetic_variation_deg(
    lat_deg: float,
    lon_deg: float,
    alt_ft: float = 0.0,
    date: datetime.date | None = None,
) -> float:
    """Return magnetic variation in degrees using the World Magnetic Model.

    Sign convention: east positive, west negative — the same as the ``--variation``
    CLI flag and as used throughout the rest of the app.
    """
    from pygeomag import GeoMag  # lazy import so the rest of the module stays fast

    if date is None:
        date = datetime.date.today()

    year_start = datetime.date(date.year, 1, 1)
    year_end = datetime.date(date.year + 1, 1, 1)
    decimal_year = date.year + (date - year_start).days / (year_end - year_start).days

    alt_km = alt_ft * 0.0003048
    result = GeoMag().calculate(glat=lat_deg, glon=lon_deg, alt=alt_km, time=decimal_year)
    return float(result.d)
