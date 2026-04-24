from __future__ import annotations

import csv
import gzip
import io
from functools import lru_cache
from typing import Any

# Navaid types and their map kind.  TACAN is military but shares the VOR
# rose display, so we include it under the "vor" kind.
_VOR_TYPES: frozenset[str] = frozenset({"VOR", "VOR-DME", "VORTAC", "TACAN"})
_NDB_TYPES: frozenset[str] = frozenset({"NDB", "NDB-DME"})


@lru_cache(maxsize=1)
def load_us_navaids() -> list[dict[str, Any]]:
    """Return US navaids (VORs and NDBs) from the bundled ourairports dataset.

    Each entry has keys: ident, name, lat, lon, kind ("vor" or "ndb").
    Requires the ``ourairports`` package to be installed.
    Returns an empty list when the package is absent or data cannot be read.
    """
    try:
        from importlib.resources import files as _res_files

        gz_bytes = (_res_files("ourairports") / "data" / "navaids.csv.gz").read_bytes()
    except (ModuleNotFoundError, FileNotFoundError, TypeError):
        return []

    navaids: list[dict[str, Any]] = []
    with gzip.open(io.BytesIO(gz_bytes), "rt", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            if row.get("iso_country") != "US":
                continue
            navtype = row.get("type", "")
            if navtype in _VOR_TYPES:
                kind = "vor"
            elif navtype in _NDB_TYPES:
                kind = "ndb"
            else:
                continue
            try:
                lat = float(row["latitude_deg"])
                lon = float(row["longitude_deg"])
            except (KeyError, TypeError, ValueError):
                continue
            ident = row.get("ident", "").strip().upper()
            if not ident:
                continue
            navaids.append(
                {
                    "ident": ident,
                    "name": row.get("name", ident).strip(),
                    "lat": lat,
                    "lon": lon,
                    "kind": kind,
                }
            )
    return navaids
