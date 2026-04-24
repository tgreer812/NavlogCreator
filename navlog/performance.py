from __future__ import annotations

import math
from typing import List, Sequence

from .geo import deg2rad, great_circle_distance_nm, initial_true_course_deg, normalize_heading, rad2deg
from .models import LegCalculation, Waypoint


def compute_leg(
    leg_no: int,
    from_wp: Waypoint,
    to_wp: Waypoint,
    tas_kt: float,
    wind_dir_true_deg: float | None,
    wind_speed_kt: float,
    variation_deg: float,
    fuel_burn_gph: float | None,
) -> LegCalculation:
    if tas_kt <= 0:
        raise ValueError("TAS must be > 0")

    distance_nm = great_circle_distance_nm(from_wp.lat_deg, from_wp.lon_deg, to_wp.lat_deg, to_wp.lon_deg)
    tc = initial_true_course_deg(from_wp.lat_deg, from_wp.lon_deg, to_wp.lat_deg, to_wp.lon_deg)

    # If a report provides variable direction, assume wind aligned with course
    # for a conservative, deterministic estimate.
    wind_dir_for_calc = tc if wind_dir_true_deg is None else wind_dir_true_deg

    wind_angle_rad = deg2rad(wind_dir_for_calc - tc)
    crosswind = wind_speed_kt * math.sin(wind_angle_rad)
    headwind = wind_speed_kt * math.cos(wind_angle_rad)

    ratio = max(-1.0, min(1.0, crosswind / tas_kt))
    wca_deg = rad2deg(math.asin(ratio))

    true_heading = normalize_heading(tc + wca_deg)
    groundspeed = tas_kt * math.cos(deg2rad(wca_deg)) - headwind

    if groundspeed <= 1.0:
        raise ValueError(
            f"Computed groundspeed {groundspeed:.1f} kt on leg {leg_no} is too low/non-positive. "
            "Check wind/TAS inputs."
        )

    ete_min = (distance_nm / groundspeed) * 60.0
    magnetic_course = normalize_heading(tc - variation_deg)
    magnetic_heading = normalize_heading(true_heading - variation_deg)
    fuel_gal = None if fuel_burn_gph is None else (ete_min / 60.0) * fuel_burn_gph

    return LegCalculation(
        leg_no=leg_no,
        from_wp=from_wp,
        to_wp=to_wp,
        true_course_deg=tc,
        variation_deg=variation_deg,
        magnetic_course_deg=magnetic_course,
        wind_dir_true_deg=normalize_heading(wind_dir_for_calc),
        wind_speed_kt=wind_speed_kt,
        wind_correction_angle_deg=wca_deg,
        true_heading_deg=true_heading,
        magnetic_heading_deg=magnetic_heading,
        distance_nm=distance_nm,
        groundspeed_kt=groundspeed,
        ete_min=ete_min,
        fuel_gal=fuel_gal,
    )


def compute_navlog(
    waypoints: Sequence[Waypoint],
    tas_kt: float,
    wind_dir_true_deg: float | None,
    wind_speed_kt: float,
    variation_deg: float,
    fuel_burn_gph: float | None,
) -> List[LegCalculation]:
    return [
        compute_leg(
            leg_no=idx + 1,
            from_wp=waypoints[idx],
            to_wp=waypoints[idx + 1],
            tas_kt=tas_kt,
            wind_dir_true_deg=wind_dir_true_deg,
            wind_speed_kt=wind_speed_kt,
            variation_deg=variation_deg,
            fuel_burn_gph=fuel_burn_gph,
        )
        for idx in range(len(waypoints) - 1)
    ]


def compute_navlog_with_leg_winds(
    waypoints: Sequence[Waypoint],
    tas_kt: float,
    leg_winds: Sequence[tuple[float | None, float]],
    variation_deg: float,
    fuel_burn_gph: float | None,
) -> List[LegCalculation]:
    expected_leg_count = len(waypoints) - 1
    if len(leg_winds) != expected_leg_count:
        raise ValueError(
            f"Expected {expected_leg_count} leg wind entries, got {len(leg_winds)}"
        )

    return [
        compute_leg(
            leg_no=idx + 1,
            from_wp=waypoints[idx],
            to_wp=waypoints[idx + 1],
            tas_kt=tas_kt,
            wind_dir_true_deg=leg_winds[idx][0],
            wind_speed_kt=leg_winds[idx][1],
            variation_deg=variation_deg,
            fuel_burn_gph=fuel_burn_gph,
        )
        for idx in range(expected_leg_count)
    ]
