from __future__ import annotations

import argparse

import airportsdata

from .airports import lookup_airport
from .formatter import format_navlog
from .geo import magnetic_variation_deg, route_midpoint
from .map import generate_map_html
from .performance import compute_navlog, compute_navlog_with_leg_winds
from .routing import build_route_waypoints
from .weather import default_weather_provider, winds_for_waypoints


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Dead reckoning/pilotage navlog creator")

    parser.add_argument("start_airport", help="Start airport ICAO code, e.g. KPAE")
    parser.add_argument("end_airport", help="End airport ICAO code, e.g. KBFI")
    parser.add_argument("--tas", type=float, required=True, help="True airspeed in knots")
    parser.add_argument(
        "--wind-dir",
        type=float,
        help="Wind direction in degrees TRUE (direction FROM which the wind blows)",
    )
    parser.add_argument("--wind-speed", type=float, help="Wind speed in knots")
    parser.add_argument(
        "--auto-winds",
        action="store_true",
        help="Fetch winds for each waypoint from the nearest reporting airport",
    )
    parser.add_argument(
        "--altitude-ft",
        type=float,
        default=3000.0,
        help="Cruise altitude in feet for wind adjustment in auto-winds mode (default: 3000)",
    )
    parser.add_argument(
        "--variation",
        type=float,
        default=None,
        help=(
            "Magnetic variation in degrees, east positive and west negative. "
            "If omitted, computed automatically from the World Magnetic Model."
        ),
    )
    parser.add_argument(
        "--max-leg-nm",
        type=float,
        default=19.9,
        help="Maximum leg distance in NM (default: 19.9)",
    )
    parser.add_argument(
        "--fuel-burn",
        type=float,
        default=None,
        help="Fuel burn in gallons per hour (optional)",
    )
    parser.add_argument(
        "--map",
        metavar="FILE",
        nargs="?",
        const="navlog_map.html",
        default=None,
        help="Generate an HTML map file (default name: navlog_map.html)",
    )

    return parser.parse_args()


def main() -> None:
    args = parse_args()

    airports = airportsdata.load("ICAO")
    start = lookup_airport(args.start_airport, airports)
    end = lookup_airport(args.end_airport, airports)

    route = build_route_waypoints(start, end, max_leg_nm=args.max_leg_nm)

    if args.variation is None:
        mid_lat, mid_lon = route_midpoint(
            [wp.lat_deg for wp in route], [wp.lon_deg for wp in route]
        )
        variation = magnetic_variation_deg(mid_lat, mid_lon, alt_ft=args.altitude_ft)
        variation_source = "WMM (auto)"
    else:
        variation = args.variation
        variation_source = "manual"

    if args.auto_winds:
        provider = default_weather_provider()
        waypoint_winds = winds_for_waypoints(
            waypoints=route,
            airports=airports,
            provider=provider,
            altitude_ft=args.altitude_ft,
        )
        leg_winds = [
            (waypoint_winds[idx].wind_dir_deg, waypoint_winds[idx].wind_speed_kt)
            for idx in range(len(route) - 1)
        ]
        legs = compute_navlog_with_leg_winds(
            waypoints=route,
            tas_kt=args.tas,
            leg_winds=leg_winds,
            variation_deg=variation,
            fuel_burn_gph=args.fuel_burn,
        )
    else:
        if args.wind_dir is None or args.wind_speed is None:
            raise SystemExit("Manual mode requires --wind-dir and --wind-speed, or use --auto-winds")

        legs = compute_navlog(
            waypoints=route,
            tas_kt=args.tas,
            wind_dir_true_deg=args.wind_dir,
            wind_speed_kt=args.wind_speed,
            variation_deg=variation,
            fuel_burn_gph=args.fuel_burn,
        )

    var_sign = "E" if variation >= 0 else "W"
    print(
        f"Route: {start.ident} -> {end.ident} | "
        f"Waypoints: {len(route)} | Legs: {len(legs)} | "
        f"Variation: {abs(variation):.1f}°{var_sign} ({variation_source})"
    )
    print(format_navlog(legs))

    if args.map is not None:
        out = generate_map_html(route, legs, airports=airports, output_path=args.map)
        print(f"Map saved: {out.resolve()}")
        import webbrowser
        webbrowser.open(out.resolve().as_uri())
