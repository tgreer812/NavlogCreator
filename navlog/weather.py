from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Iterable, Mapping, Protocol, Sequence

import requests

from .geo import great_circle_distance_nm
from .models import Waypoint

NOAA_METAR_JSON_URL = "https://aviationweather.gov/api/data/metar"


class WeatherFetchError(RuntimeError):
    """Raised when a weather source fails to provide usable data."""


@dataclass(frozen=True)
class WindObservation:
    station: str
    source: str
    raw_metar: str | None
    wind_dir_deg: int | None
    wind_speed_kt: int | None
    wind_gust_kt: int | None
    is_variable: bool


@dataclass(frozen=True)
class WaypointWind:
    waypoint_ident: str
    station: str
    source: str
    wind_dir_deg: float | None
    wind_speed_kt: float


class WeatherProvider(Protocol):
    name: str

    def get_wind(self, station: str) -> WindObservation:
        ...


_WIND_RE = re.compile(r"\b(?P<dir>\d{3}|VRB)(?P<spd>\d{2,3})(G(?P<gst>\d{2,3}))?KT\b")


def parse_metar_wind(raw_metar: str) -> tuple[int | None, int | None, int | None, bool]:
    """Parse wind group from raw METAR text."""
    match = _WIND_RE.search(raw_metar)
    if not match:
        return None, None, None, False

    wind_dir = match.group("dir")
    is_variable = wind_dir == "VRB"
    direction = None if is_variable else int(wind_dir)
    speed = int(match.group("spd"))
    gust_raw = match.group("gst")
    gust = int(gust_raw) if gust_raw else None
    return direction, speed, gust, is_variable


def _coerce_int(value: Any) -> int | None:
    if value is None:
        return None
    if isinstance(value, str) and not value.strip():
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _extract_first_record(payload: Any) -> Mapping[str, Any] | None:
    if isinstance(payload, list):
        return payload[0] if payload and isinstance(payload[0], Mapping) else None
    if isinstance(payload, Mapping):
        if "data" in payload and isinstance(payload["data"], list):
            data = payload["data"]
            return data[0] if data and isinstance(data[0], Mapping) else None
        return payload
    return None


class AvwxWeatherProvider:
    name = "avwx"

    def get_wind(self, station: str) -> WindObservation:
        ident = station.upper()

        try:
            from avwx.current.metar import Metar
        except Exception as exc:  # pragma: no cover
            raise WeatherFetchError("avwx-engine is not installed or failed to import") from exc

        try:
            metar = Metar(ident)
            metar.update()
        except Exception as exc:
            raise WeatherFetchError(f"AVWX METAR fetch failed for {ident}") from exc

        raw = getattr(metar, "raw", None)
        data = getattr(metar, "data", None)

        direction = None
        speed = None
        gust = None
        variable = False

        if data is not None:
            wind_dir = getattr(data, "wind_direction", None)
            wind_speed = getattr(data, "wind_speed", None)
            wind_gust = getattr(data, "wind_gust", None)
            direction = _coerce_int(getattr(wind_dir, "value", None))
            speed = _coerce_int(getattr(wind_speed, "value", None))
            gust = _coerce_int(getattr(wind_gust, "value", None))

        if isinstance(raw, str):
            parsed_dir, parsed_speed, parsed_gust, parsed_variable = parse_metar_wind(raw)
            if direction is None:
                direction = parsed_dir
            if speed is None:
                speed = parsed_speed
            if gust is None:
                gust = parsed_gust
            variable = parsed_variable

        if speed is None:
            raise WeatherFetchError(f"AVWX did not return usable wind data for {ident}")

        return WindObservation(
            station=ident,
            source=self.name,
            raw_metar=raw if isinstance(raw, str) else None,
            wind_dir_deg=direction,
            wind_speed_kt=speed,
            wind_gust_kt=gust,
            is_variable=variable,
        )


class NoaaMetarWeatherProvider:
    name = "noaa"

    def __init__(self, timeout_sec: float = 10.0) -> None:
        self.timeout_sec = timeout_sec

    def get_wind(self, station: str) -> WindObservation:
        ident = station.upper()

        try:
            response = requests.get(
                NOAA_METAR_JSON_URL,
                params={"ids": ident, "format": "json"},
                timeout=self.timeout_sec,
            )
            response.raise_for_status()
            payload = response.json()
        except Exception as exc:
            raise WeatherFetchError(f"NOAA METAR request failed for {ident}") from exc

        record = _extract_first_record(payload)
        if record is None:
            raise WeatherFetchError(f"NOAA METAR payload was empty for {ident}")

        raw_metar = record.get("rawOb") or record.get("raw_text") or record.get("rawText")

        direction = _coerce_int(record.get("wdir") or record.get("wind_dir_degrees"))
        speed = _coerce_int(record.get("wspd") or record.get("wind_speed_kt"))
        gust = _coerce_int(record.get("wgst") or record.get("wind_gust_kt"))
        variable = False

        if isinstance(raw_metar, str):
            parsed_dir, parsed_speed, parsed_gust, parsed_variable = parse_metar_wind(raw_metar)
            if direction is None:
                direction = parsed_dir
            if speed is None:
                speed = parsed_speed
            if gust is None:
                gust = parsed_gust
            variable = parsed_variable

        if speed is None:
            raise WeatherFetchError(f"NOAA did not return usable wind data for {ident}")

        return WindObservation(
            station=ident,
            source=self.name,
            raw_metar=raw_metar if isinstance(raw_metar, str) else None,
            wind_dir_deg=direction,
            wind_speed_kt=speed,
            wind_gust_kt=gust,
            is_variable=variable,
        )


class CompositeWeatherProvider:
    name = "composite"

    def __init__(self, providers: Iterable[WeatherProvider]) -> None:
        self.providers = list(providers)

    def get_wind(self, station: str) -> WindObservation:
        errors: list[str] = []
        for provider in self.providers:
            try:
                return provider.get_wind(station)
            except WeatherFetchError as exc:
                errors.append(f"{provider.name}: {exc}")

        raise WeatherFetchError("All weather providers failed: " + " | ".join(errors))


def default_weather_provider() -> CompositeWeatherProvider:
    return CompositeWeatherProvider([AvwxWeatherProvider(), NoaaMetarWeatherProvider()])


def adjust_wind_for_altitude(
    wind_dir_deg: float | None,
    wind_speed_kt: float,
    altitude_ft: float,
) -> tuple[float | None, float]:
    """Apply a simple training-style adjustment from surface winds to cruise altitude.

    This is a heuristic when winds-aloft products are not directly integrated:
    - Direction veers ~5 degrees per 2,000 ft (capped at 30 degrees)
    - Speed increases ~2 kt per 2,000 ft
    """
    altitude_ft = max(0.0, altitude_ft)
    levels = altitude_ft / 2000.0
    dir_shift_deg = min(30.0, levels * 5.0)
    speed_add = levels * 2.0

    adjusted_dir = None if wind_dir_deg is None else (wind_dir_deg + dir_shift_deg) % 360.0
    adjusted_speed = max(0.0, wind_speed_kt + speed_add)
    return adjusted_dir, adjusted_speed


def winds_for_waypoints(
    waypoints: Sequence[Waypoint],
    airports: Mapping[str, Mapping[str, Any]],
    provider: WeatherProvider,
    altitude_ft: float,
    max_station_distance_nm: float | None = None,
) -> list[WaypointWind]:
    """Fetch wind for each waypoint from the nearest reporting airport."""
    station_cache: dict[str, WindObservation] = {}
    results: list[WaypointWind] = []

    for waypoint in waypoints:
        candidates = _nearest_airports(
            lat_deg=waypoint.lat_deg,
            lon_deg=waypoint.lon_deg,
            airports=airports,
            max_distance_nm=max_station_distance_nm,
        )
        if not candidates:
            raise WeatherFetchError(f"No airport candidates found near waypoint {waypoint.ident}.")

        observation = None
        station = None
        attempted: list[str] = []

        for candidate in candidates:
            attempted.append(candidate)
            if candidate in station_cache:
                observation = station_cache[candidate]
                station = candidate
                break

            try:
                fetched = provider.get_wind(candidate)
            except WeatherFetchError:
                continue

            station_cache[candidate] = fetched
            observation = fetched
            station = candidate
            break

        if observation is None or station is None:
            raise WeatherFetchError(
                "No usable reporting station near waypoint "
                f"{waypoint.ident}. Tried: {', '.join(attempted[:10])}"
            )

        if observation.wind_speed_kt is None:
            raise WeatherFetchError(
                f"No usable wind speed from station {station} for waypoint {waypoint.ident}."
            )

        adjusted_dir, adjusted_speed = adjust_wind_for_altitude(
            wind_dir_deg=observation.wind_dir_deg,
            wind_speed_kt=float(observation.wind_speed_kt),
            altitude_ft=altitude_ft,
        )

        results.append(
            WaypointWind(
                waypoint_ident=waypoint.ident,
                station=station,
                source=observation.source,
                wind_dir_deg=adjusted_dir,
                wind_speed_kt=adjusted_speed,
            )
        )

    return results


def _nearest_airports(
    lat_deg: float,
    lon_deg: float,
    airports: Mapping[str, Mapping[str, Any]],
    max_distance_nm: float | None = None,
    limit: int = 25,
) -> list[str]:
    distances: list[tuple[float, str]] = []

    for ident, airport in airports.items():
        try:
            apt_lat = float(airport["lat"])
            apt_lon = float(airport["lon"])
        except (KeyError, TypeError, ValueError):
            continue

        distance = great_circle_distance_nm(lat_deg, lon_deg, apt_lat, apt_lon)
        if max_distance_nm is not None and distance > max_distance_nm:
            continue

        distances.append((distance, ident))

    distances.sort(key=lambda x: x[0])
    return [ident for _, ident in distances[:limit]]


def nearest_reporting_airport(
    lat_deg: float,
    lon_deg: float,
    airports: Mapping[str, Mapping[str, Any]],
    max_distance_nm: float | None = None,
) -> str | None:
    """Return nearest airport identifier to use as a reporting station for a point."""
    nearest_ident = None
    nearest_distance = None

    for ident, airport in airports.items():
        try:
            apt_lat = float(airport["lat"])
            apt_lon = float(airport["lon"])
        except (KeyError, TypeError, ValueError):
            continue

        distance = great_circle_distance_nm(lat_deg, lon_deg, apt_lat, apt_lon)
        if nearest_distance is None or distance < nearest_distance:
            nearest_ident = ident
            nearest_distance = distance

    if nearest_ident is None:
        return None

    if max_distance_nm is not None and nearest_distance is not None and nearest_distance > max_distance_nm:
        return None

    return nearest_ident
