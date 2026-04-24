from __future__ import annotations

import csv
import math
import random
import re
import string
from pathlib import Path
from typing import Any

import requests

FAA_FIXES_ENDPOINT = "https://nfdc.faa.gov/nfdcApps/controllers/PublicDataController/getLidData"
QUERY_TYPE = "LIDFIXESWAYPOINTS"
PAGE_SIZE = 1000
DEFAULT_OUTPUT = Path("navlog/data/faa_fixes_waypoints.csv")

# Examples parsed:
#   42-07-12.6800N 071-08-30.3400W
#   ... 14-10-07.5400S 170-58-03.1200W
_COORD_RE = re.compile(
    r"(?P<latd>\d{2})-(?P<latm>\d{2})-(?P<lats>\d{2}(?:\.\d+)?)"
    r"(?P<lathem>[NS])\s+"
    r"(?P<lond>\d{3})-(?P<lonm>\d{2})-(?P<lons>\d{2}(?:\.\d+)?)"
    r"(?P<lonhem>[EW])"
)


def _rand_token(n: int = 24) -> str:
    # Matches the site client behavior; endpoint accepts any random token.
    alphabet = string.ascii_letters + string.digits
    return "".join(random.choice(alphabet) for _ in range(n))


def _dms_to_decimal(deg: str, minutes: str, seconds: str, hemisphere: str) -> float:
    value = float(deg) + float(minutes) / 60.0 + float(seconds) / 3600.0
    if hemisphere in {"S", "W"}:
        value *= -1.0
    return value


def _parse_description_coords(description: str) -> tuple[float, float] | None:
    m = _COORD_RE.search(description)
    if not m:
        return None
    lat = _dms_to_decimal(m.group("latd"), m.group("latm"), m.group("lats"), m.group("lathem"))
    lon = _dms_to_decimal(m.group("lond"), m.group("lonm"), m.group("lons"), m.group("lonhem"))
    return lat, lon


def _fetch_page(session: requests.Session, start: int, length: int) -> dict[str, Any]:
    payload = {
        "dataType": QUERY_TYPE,
        "start": start,
        "length": length,
        "sortcolumn": "fix_identifier",
        "sortdir": "asc",
        "searchval": "",
        "r": _rand_token(24),
    }
    resp = session.post(FAA_FIXES_ENDPOINT, data=payload, timeout=60)
    resp.raise_for_status()
    return resp.json()


def scrape_all_fixes(output_csv: Path = DEFAULT_OUTPUT) -> tuple[int, int]:
    output_csv.parent.mkdir(parents=True, exist_ok=True)

    with requests.Session() as session:
        first = _fetch_page(session, start=0, length=PAGE_SIZE)
        total_rows = int(first.get("totalrows", 0))
        total_pages = max(1, math.ceil(total_rows / PAGE_SIZE))

        rows: list[dict[str, Any]] = []

        def add_rows(page_data: dict[str, Any]) -> None:
            for item in page_data.get("data") or []:
                ident = str(item.get("fix_identifier") or "").strip().upper()
                state = str(item.get("state") or "").strip().upper()
                description = str(item.get("description") or "").strip()
                if not ident or not description:
                    continue
                parsed = _parse_description_coords(description)
                if not parsed:
                    continue
                lat, lon = parsed
                rows.append(
                    {
                        "ident": ident,
                        "state": state,
                        "description": description,
                        "latitude_deg": f"{lat:.8f}",
                        "longitude_deg": f"{lon:.8f}",
                    }
                )

        add_rows(first)

        for page_index in range(1, total_pages):
            page_start = page_index * PAGE_SIZE
            page_json = _fetch_page(session, start=page_start, length=PAGE_SIZE)
            add_rows(page_json)

    with output_csv.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=["ident", "state", "description", "latitude_deg", "longitude_deg"],
        )
        writer.writeheader()
        writer.writerows(rows)

    return total_rows, len(rows)


if __name__ == "__main__":
    total, kept = scrape_all_fixes(DEFAULT_OUTPUT)
    print(f"FAA rows: {total}")
    print(f"CSV rows with parsed coordinates: {kept}")
    print(f"Wrote: {DEFAULT_OUTPUT}")
