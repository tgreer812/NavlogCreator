from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Waypoint:
    ident: str
    lat_deg: float
    lon_deg: float


@dataclass(frozen=True)
class LegCalculation:
    leg_no: int
    from_wp: Waypoint
    to_wp: Waypoint
    true_course_deg: float
    variation_deg: float
    magnetic_course_deg: float
    wind_dir_true_deg: float
    wind_speed_kt: float
    wind_correction_angle_deg: float
    true_heading_deg: float
    magnetic_heading_deg: float
    distance_nm: float
    groundspeed_kt: float
    ete_min: float
    fuel_gal: float | None
