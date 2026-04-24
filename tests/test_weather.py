import pytest

from navlog.weather import (
    CompositeWeatherProvider,
    NoaaMetarWeatherProvider,
    WeatherFetchError,
    WindObservation,
    adjust_wind_for_altitude,
    nearest_reporting_airport,
    parse_metar_wind,
    winds_for_waypoints,
)
from navlog.models import Waypoint


def test_parse_metar_wind_standard_group() -> None:
    raw = "KPAE 241353Z 24018G25KT 10SM FEW020 12/08 A2992"
    direction, speed, gust, variable = parse_metar_wind(raw)

    assert direction == 240
    assert speed == 18
    assert gust == 25
    assert variable is False


def test_parse_metar_wind_variable_direction() -> None:
    raw = "KSEA 241353Z VRB06KT 10SM SCT040 09/06 A3010"
    direction, speed, gust, variable = parse_metar_wind(raw)

    assert direction is None
    assert speed == 6
    assert gust is None
    assert variable is True


def test_noaa_provider_parses_json_fields(monkeypatch: pytest.MonkeyPatch) -> None:
    class FakeResponse:
        def raise_for_status(self) -> None:
            return None

        def json(self):
            return [{"rawOb": "KPAE 241353Z 23012KT 10SM CLR 12/08 A2992", "wdir": 230, "wspd": 12}]

    def fake_get(*args, **kwargs):
        return FakeResponse()

    monkeypatch.setattr("navlog.weather.requests.get", fake_get)

    provider = NoaaMetarWeatherProvider()
    obs = provider.get_wind("KPAE")

    assert obs.station == "KPAE"
    assert obs.wind_dir_deg == 230
    assert obs.wind_speed_kt == 12


def test_composite_provider_falls_back() -> None:
    class FailingProvider:
        name = "fail"

        def get_wind(self, station: str) -> WindObservation:
            raise WeatherFetchError("boom")

    class SuccessProvider:
        name = "ok"

        def get_wind(self, station: str) -> WindObservation:
            return WindObservation(
                station=station,
                source="ok",
                raw_metar="TEST",
                wind_dir_deg=180,
                wind_speed_kt=12,
                wind_gust_kt=None,
                is_variable=False,
            )

    provider = CompositeWeatherProvider([FailingProvider(), SuccessProvider()])
    obs = provider.get_wind("KPAE")

    assert obs.source == "ok"
    assert obs.wind_speed_kt == 12


def test_composite_provider_raises_when_all_fail() -> None:
    class FailingProvider:
        name = "fail"

        def get_wind(self, station: str) -> WindObservation:
            raise WeatherFetchError("boom")

    provider = CompositeWeatherProvider([FailingProvider()])

    with pytest.raises(WeatherFetchError):
        provider.get_wind("KPAE")


def test_nearest_reporting_airport_returns_closest_ident() -> None:
    airports = {
        "KPAE": {"lat": 47.9063, "lon": -122.281},
        "KBFI": {"lat": 47.53, "lon": -122.301},
        "KSEA": {"lat": 47.449, "lon": -122.309},
    }

    nearest = nearest_reporting_airport(47.90, -122.29, airports)
    assert nearest == "KPAE"


def test_adjust_wind_for_altitude_changes_direction_and_speed() -> None:
    direction, speed = adjust_wind_for_altitude(220.0, 10.0, altitude_ft=6000)
    assert direction == pytest.approx(235.0)
    assert speed == pytest.approx(16.0)


def test_winds_for_waypoints_uses_nearest_airport_and_adjusts() -> None:
    airports = {
        "WA61": {"lat": 47.901, "lon": -122.286},
        "KPAE": {"lat": 47.9063, "lon": -122.281},
        "KBFI": {"lat": 47.53, "lon": -122.301},
    }
    waypoints = [
        Waypoint("WP1", 47.90, -122.29),
        Waypoint("WP2", 47.54, -122.30),
    ]

    class FakeProvider:
        name = "fake"

        def get_wind(self, station: str) -> WindObservation:
            if station == "WA61":
                raise WeatherFetchError("no report")
            return WindObservation(
                station=station,
                source="fake",
                raw_metar="TEST",
                wind_dir_deg=200,
                wind_speed_kt=10,
                wind_gust_kt=None,
                is_variable=False,
            )

    winds = winds_for_waypoints(
        waypoints=waypoints,
        airports=airports,
        provider=FakeProvider(),
        altitude_ft=4000,
    )

    assert winds[0].station == "KPAE"
    assert winds[1].station == "KBFI"
    assert winds[0].wind_dir_deg == pytest.approx(210.0)
    assert winds[0].wind_speed_kt == pytest.approx(14.0)
