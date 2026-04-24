from __future__ import annotations

from typing import Iterable, List, Sequence

from .models import LegCalculation


def _fmt_heading(value: float) -> str:
    return f"{round(value):03d}"


def _fmt_signed(value: float) -> str:
    return f"{value:+.1f}"


def format_navlog(legs: Iterable[LegCalculation]) -> str:
    legs_list = list(legs)
    if not legs_list:
        return "No legs generated."

    has_fuel = legs_list[0].fuel_gal is not None
    headers = [
        "LEG",
        "FROM",
        "TO",
        "TC",
        "VAR",
        "MC",
        "WIND",
        "WCA",
        "TH",
        "MH",
        "DIST",
        "GS",
        "ETE",
    ]
    if has_fuel:
        headers.append("FUEL")

    rows: List[List[str]] = []
    total_dist = 0.0
    total_time = 0.0
    total_fuel = 0.0

    for leg in legs_list:
        total_dist += leg.distance_nm
        total_time += leg.ete_min
        if leg.fuel_gal is not None:
            total_fuel += leg.fuel_gal

        row = [
            str(leg.leg_no),
            leg.from_wp.ident,
            leg.to_wp.ident,
            _fmt_heading(leg.true_course_deg),
            _fmt_signed(leg.variation_deg),
            _fmt_heading(leg.magnetic_course_deg),
            f"{_fmt_heading(leg.wind_dir_true_deg)}/{round(leg.wind_speed_kt):02d}",
            _fmt_signed(leg.wind_correction_angle_deg),
            _fmt_heading(leg.true_heading_deg),
            _fmt_heading(leg.magnetic_heading_deg),
            f"{leg.distance_nm:.1f}",
            f"{leg.groundspeed_kt:.1f}",
            f"{leg.ete_min:.1f}",
        ]
        if has_fuel:
            row.append(f"{leg.fuel_gal:.2f}")
        rows.append(row)

    widths = [len(h) for h in headers]
    for row in rows:
        for i, cell in enumerate(row):
            widths[i] = max(widths[i], len(cell))

    def fmt_row(cells: Sequence[str]) -> str:
        return " | ".join(cell.ljust(widths[i]) for i, cell in enumerate(cells))

    sep = "-+-".join("-" * w for w in widths)
    lines = [fmt_row(headers), sep]
    lines.extend(fmt_row(r) for r in rows)
    lines.append(sep)

    summary = f"TOTAL DIST: {total_dist:.1f} NM | TOTAL ETE: {total_time:.1f} min"
    if has_fuel:
        summary += f" | TOTAL FUEL: {total_fuel:.2f} gal"
    lines.append(summary)

    return "\n".join(lines)
