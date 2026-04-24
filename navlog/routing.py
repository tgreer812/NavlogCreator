from __future__ import annotations

import math
from typing import List, Sequence

from .geo import angular_distance_rad, deg2rad, great_circle_distance_nm, rad2deg
from .models import Waypoint


def interpolate_great_circle(start: Waypoint, end: Waypoint, fractions: Sequence[float]) -> List[Waypoint]:
    """Interpolate points along the great circle using spherical linear interpolation."""
    lat1 = deg2rad(start.lat_deg)
    lon1 = deg2rad(start.lon_deg)
    lat2 = deg2rad(end.lat_deg)
    lon2 = deg2rad(end.lon_deg)

    delta = angular_distance_rad(lat1, lon1, lat2, lon2)
    if delta == 0:
        return [
            Waypoint(ident=f"WP{i + 1:02d}", lat_deg=start.lat_deg, lon_deg=start.lon_deg)
            for i, _ in enumerate(fractions)
        ]

    points: List[Waypoint] = []
    sin_delta = math.sin(delta)

    for i, f in enumerate(fractions):
        a = math.sin((1 - f) * delta) / sin_delta
        b = math.sin(f * delta) / sin_delta

        x = a * math.cos(lat1) * math.cos(lon1) + b * math.cos(lat2) * math.cos(lon2)
        y = a * math.cos(lat1) * math.sin(lon1) + b * math.cos(lat2) * math.sin(lon2)
        z = a * math.sin(lat1) + b * math.sin(lat2)

        lat_i = math.atan2(z, math.sqrt(x * x + y * y))
        lon_i = math.atan2(y, x)

        points.append(Waypoint(ident=f"WP{i + 1:02d}", lat_deg=rad2deg(lat_i), lon_deg=rad2deg(lon_i)))

    return points


def build_route_waypoints(start: Waypoint, end: Waypoint, max_leg_nm: float) -> List[Waypoint]:
    if max_leg_nm <= 0:
        raise ValueError("max_leg_nm must be > 0")

    total_nm = great_circle_distance_nm(start.lat_deg, start.lon_deg, end.lat_deg, end.lon_deg)
    if total_nm <= max_leg_nm:
        return [start, end]

    leg_count = math.ceil(total_nm / max_leg_nm)
    internal_count = leg_count - 1
    fractions = [(i + 1) / leg_count for i in range(internal_count)]
    internals = interpolate_great_circle(start, end, fractions)

    return [start, *internals, end]
