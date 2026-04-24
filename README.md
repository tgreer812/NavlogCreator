# NavlogCreator

Dead reckoning/pilotage navlog generator.

Given a start and end airport ICAO, this tool:

- Looks up airport coordinates
- Creates intermediate waypoints so each leg is `< 20 NM` (or your chosen max)
- Computes per-leg navigation values (true course, magnetic course, wind correction angle, heading, groundspeed, ETE)
- Prints a paper-style navlog table

## Setup

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## Project Layout

```text
navlog/
	models.py
	geo.py
	routing.py
	performance.py
	formatter.py
	airports.py
	weather.py
	cli.py
tests/
	test_routing.py
	test_performance.py
	test_formatter.py
	test_weather.py
```

## Usage

```powershell
python navlog_creator.py KPAE KBFI --tas 110 --wind-dir 240 --wind-speed 18 --variation 15 --fuel-burn 8.5
```

Automatic waypoint winds from nearest reporting airports:

```powershell
python navlog_creator.py KPAE KBFI --tas 110 --auto-winds --altitude-ft 5500 --variation 15 --fuel-burn 8.5
```

Notes:
- `--variation` uses aviation sign convention where **east is positive**, **west is negative**.
- Wind direction is in degrees **true** and is the direction the wind is **from**.
- Default max leg length is `19.9 NM` so each leg is strictly under 20 NM.
- `--auto-winds` fetches winds for each waypoint from the nearest reporting airport.
- `--altitude-ft` applies a cruise-altitude wind adjustment heuristic to station winds.

## Example Output

The script prints a table like:

- Leg/from-to identifiers
- TC / Var / MC
- Wind / WCA
- TH / MH
- Dist / GS / ETE / Fuel
- Running totals

## Unit Tests

```powershell
pytest -q
```

## Weather Data Module

`navlog/weather.py` provides a modular weather layer with provider fallback:

- `AvwxWeatherProvider` (primary): uses `avwx-engine` for METAR retrieval/parsing
- `NoaaMetarWeatherProvider` (fallback): uses AviationWeather JSON API
- `CompositeWeatherProvider`: tries sources in order and falls back automatically

It also includes:

- METAR wind-group parsing (`parse_metar_wind`)
- nearest reporting-airport lookup for non-airport waypoints (`nearest_reporting_airport`)
