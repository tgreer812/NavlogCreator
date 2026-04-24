from __future__ import annotations

import csv
import warnings
from pathlib import Path
from typing import Any, Protocol


class FixesProvider(Protocol):
    """Abstract provider interface for published fixes/waypoints."""

    def load_us_fixes(self) -> list[dict[str, Any]]:
        """Return fixes with ident, name, lat, lon, kind keys."""


class CsvFixesProvider:
    """CSV-backed provider for FAA fixes/waypoints data."""

    def __init__(self, csv_path: Path | None = None) -> None:
        self._csv_path = csv_path or Path(__file__).with_name("data") / "faa_fixes_waypoints.csv"

    def load_us_fixes(self) -> list[dict[str, Any]]:
        if not self._csv_path.exists():
            warnings.warn(
                f"FAA fixes CSV missing at {self._csv_path}. Run scripts/scrape_faa_fixes_waypoints.py",
                stacklevel=2,
            )
            return []

        fixes: list[dict[str, Any]] = []
        with self._csv_path.open("r", encoding="utf-8", newline="") as f:
            for row in csv.DictReader(f):
                ident = str(row.get("ident") or "").strip().upper()
                if not ident:
                    continue
                try:
                    lat = float(row["latitude_deg"])
                    lon = float(row["longitude_deg"])
                except (KeyError, TypeError, ValueError):
                    continue
                fixes.append(
                    {
                        "ident": ident,
                        "name": str(row.get("description") or ident),
                        "lat": lat,
                        "lon": lon,
                        "kind": "fix",
                    }
                )
        return fixes
