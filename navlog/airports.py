from __future__ import annotations

from typing import Any, Mapping

from .models import Waypoint


def lookup_airport(ident: str, airports: Mapping[str, Mapping[str, Any]]) -> Waypoint:
    ident_u = ident.upper()
    try:
        airport = airports[ident_u]
    except KeyError as exc:
        raise ValueError(f"Airport '{ident}' not found in airports database.") from exc

    return Waypoint(ident=ident_u, lat_deg=float(airport["lat"]), lon_deg=float(airport["lon"]))
