import pytest
import airportsdata

from navlog.models import Waypoint
from navlog.performance import compute_leg, compute_navlog, compute_navlog_with_leg_winds


def test_compute_leg_basic_fields() -> None:
    a = Waypoint("A", 47.9063, -122.281)
    b = Waypoint("B", 47.53, -122.301)

    leg = compute_leg(
        leg_no=1,
        from_wp=a,
        to_wp=b,
        tas_kt=110,
        wind_dir_true_deg=240,
        wind_speed_kt=18,
        variation_deg=15,
        fuel_burn_gph=8.5,
    )

    assert leg.distance_nm > 0
    assert leg.groundspeed_kt > 1.0
    assert leg.ete_min > 0
    assert leg.fuel_gal is not None
    assert leg.magnetic_heading_deg == pytest.approx((leg.true_heading_deg - 15) % 360, abs=0.2)


def test_low_groundspeed_raises() -> None:
    a = Waypoint("A", 0.0, 0.0)
    b = Waypoint("B", 0.0, 1.0)

    with pytest.raises(ValueError):
        compute_leg(
            leg_no=1,
            from_wp=a,
            to_wp=b,
            tas_kt=60,
            wind_dir_true_deg=90,
            wind_speed_kt=100,
            variation_deg=0,
            fuel_burn_gph=None,
        )


def test_compute_navlog_returns_n_minus_one_legs() -> None:
    waypoints = [
        Waypoint("W1", 47.0, -122.0),
        Waypoint("W2", 47.1, -122.1),
        Waypoint("W3", 47.2, -122.2),
    ]

    legs = compute_navlog(
        waypoints=waypoints,
        tas_kt=100,
        wind_dir_true_deg=200,
        wind_speed_kt=10,
        variation_deg=14,
        fuel_burn_gph=8,
    )

    assert len(legs) == 2
    assert [leg.leg_no for leg in legs] == [1, 2]


def test_compute_navlog_with_leg_winds_uses_each_leg_entry() -> None:
    waypoints = [
        Waypoint("W1", 47.0, -122.0),
        Waypoint("W2", 47.1, -122.1),
        Waypoint("W3", 47.2, -122.2),
    ]

    legs = compute_navlog_with_leg_winds(
        waypoints=waypoints,
        tas_kt=105,
        leg_winds=[(220.0, 12.0), (190.0, 20.0)],
        variation_deg=14,
        fuel_burn_gph=8,
    )

    assert len(legs) == 2
    assert legs[0].wind_dir_true_deg == pytest.approx(220.0, abs=0.5)
    assert legs[1].wind_dir_true_deg == pytest.approx(190.0, abs=0.5)


def test_compute_leg_variable_wind_direction_falls_back_to_course() -> None:
    a = Waypoint("A", 47.9063, -122.281)
    b = Waypoint("B", 47.53, -122.301)

    leg = compute_leg(
        leg_no=1,
        from_wp=a,
        to_wp=b,
        tas_kt=110,
        wind_dir_true_deg=None,
        wind_speed_kt=12,
        variation_deg=15,
        fuel_burn_gph=8.5,
    )

    assert leg.wind_dir_true_deg == pytest.approx(leg.true_course_deg, abs=0.5)


def test_initial_headings_for_user_waypoint_chain_no_wind() -> None:
    # Coordinates for JASEN and RAMAY are fixed published waypoint positions.
    # Airport endpoints are pulled from the same airports database used by the app.
    airports = airportsdata.load("ICAO")
    waypoints = [
        Waypoint("KJYO", float(airports["KJYO"]["lat"]), float(airports["KJYO"]["lon"])),
        Waypoint("JASEN", 39.060694, -77.868108),
        Waypoint("RAMAY", 38.960714, -78.216392),
        Waypoint("KLUA", float(airports["KLUA"]["lat"]), float(airports["KLUA"]["lon"])),
    ]

    legs = compute_navlog(
        waypoints=waypoints,
        tas_kt=110,
        wind_dir_true_deg=0.0,
        wind_speed_kt=0.0,
        variation_deg=0.0,
        fuel_burn_gph=None,
    )

    true_courses = [leg.true_course_deg for leg in legs]
    true_headings = [leg.true_heading_deg for leg in legs]

    assert true_courses[0] == pytest.approx(266.0, abs=0.5)
    assert true_courses[1] == pytest.approx(249.8, abs=0.5)
    assert true_courses[2] == pytest.approx(217.1, abs=0.5)
    # With zero wind, heading should match course.
    assert true_headings == pytest.approx(true_courses, abs=0.1)
