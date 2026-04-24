from navlog.geo import great_circle_distance_nm
from navlog.models import Waypoint
from navlog.routing import build_route_waypoints


def test_route_waypoints_keep_all_legs_under_max_limit() -> None:
    start = Waypoint("KPAE", 47.9063, -122.281)
    end = Waypoint("KBFI", 47.53, -122.301)

    route = build_route_waypoints(start, end, max_leg_nm=19.9)

    assert len(route) >= 2
    for idx in range(len(route) - 1):
        leg_nm = great_circle_distance_nm(
            route[idx].lat_deg,
            route[idx].lon_deg,
            route[idx + 1].lat_deg,
            route[idx + 1].lon_deg,
        )
        assert leg_nm < 20.0


def test_invalid_max_leg_raises() -> None:
    start = Waypoint("A", 0.0, 0.0)
    end = Waypoint("B", 1.0, 1.0)

    try:
        build_route_waypoints(start, end, max_leg_nm=0)
    except ValueError as exc:
        assert "max_leg_nm" in str(exc)
    else:
        raise AssertionError("Expected ValueError for non-positive max leg")
