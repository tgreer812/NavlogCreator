from navlog.formatter import format_navlog
from navlog.models import LegCalculation, Waypoint


def _sample_leg(leg_no: int, fuel: float | None) -> LegCalculation:
    a = Waypoint("A", 0.0, 0.0)
    b = Waypoint("B", 1.0, 1.0)
    return LegCalculation(
        leg_no=leg_no,
        from_wp=a,
        to_wp=b,
        true_course_deg=180.0,
        variation_deg=10.0,
        magnetic_course_deg=170.0,
        wind_dir_true_deg=240.0,
        wind_speed_kt=20.0,
        wind_correction_angle_deg=5.0,
        true_heading_deg=185.0,
        magnetic_heading_deg=175.0,
        distance_nm=12.5,
        groundspeed_kt=100.0,
        ete_min=7.5,
        fuel_gal=fuel,
    )


def test_format_navlog_with_fuel_totals() -> None:
    output = format_navlog([_sample_leg(1, 1.0), _sample_leg(2, 1.2)])
    assert "TOTAL DIST: 25.0 NM" in output
    assert "TOTAL ETE: 15.0 min" in output
    assert "TOTAL FUEL: 2.20 gal" in output
    assert "FUEL" in output


def test_format_navlog_without_fuel_column() -> None:
    output = format_navlog([_sample_leg(1, None)])
    assert "TOTAL DIST: 12.5 NM" in output
    assert "TOTAL ETE: 7.5 min" in output
    assert "TOTAL FUEL" not in output
