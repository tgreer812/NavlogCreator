from __future__ import annotations

import datetime

import pytest

from navlog.geo import magnetic_variation_deg, route_midpoint


class TestRouteMidpoint:
    def test_two_point_midpoint(self):
        lat, lon = route_midpoint([0.0, 10.0], [20.0, 40.0])
        assert lat == pytest.approx(5.0)
        assert lon == pytest.approx(30.0)

    def test_single_point(self):
        lat, lon = route_midpoint([39.0], [-77.5])
        assert lat == pytest.approx(39.0)
        assert lon == pytest.approx(-77.5)


class TestMagneticVariation:
    def test_northern_virginia_is_west(self):
        # Northern Virginia (KJYO area) has ~10°W declination as of 2026.
        var = magnetic_variation_deg(39.1, -77.6, alt_ft=3000.0, date=datetime.date(2026, 4, 24))
        assert var < 0, "Should be westerly (negative)"
        assert var == pytest.approx(-10.4, abs=1.0), "Expected ~10°W for northern VA"

    def test_eastern_us_is_west(self):
        # Broad check: the entire eastern seaboard is westerly declination.
        var = magnetic_variation_deg(40.0, -74.0, alt_ft=0.0, date=datetime.date(2026, 1, 1))
        assert var < 0

    def test_eastern_hemisphere_can_be_east(self):
        # Central Europe (Prague) has ~4°E declination.
        var = magnetic_variation_deg(50.1, 14.4, alt_ft=0.0, date=datetime.date(2026, 1, 1))
        assert var > 0, "Central Europe should be easterly (positive)"

    def test_defaults_to_today_without_error(self):
        # Should not raise even without an explicit date.
        var = magnetic_variation_deg(39.1, -77.6)
        assert isinstance(var, float)
