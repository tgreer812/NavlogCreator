# Copilot Instructions

## Architecture Rules

- Keep business logic modular and separated by responsibility.
- Avoid putting route math, wind correction, formatting, and CLI parsing in one file.
- Prefer this structure:
  - `navlog/models.py` for dataclasses and shared types
  - `navlog/geo.py` for geometry helpers
  - `navlog/routing.py` for waypoint generation and leg spacing
  - `navlog/performance.py` for heading/wind/ETE/fuel computations
  - `navlog/formatter.py` for paper-style navlog rendering
  - `navlog/cli.py` for argument parsing and orchestration
- Keep top-level scripts (for example `navlog_creator.py`) as thin wrappers.

## Testing Rules

- Add or update unit tests for any behavior change before merging.
- Prefer unit tests over manual script runs for regression safety.
- Test numerics with tolerances (`pytest.approx`) instead of exact float equality.
- Maintain coverage for:
  - Leg splitting (`< 20 NM` behavior)
  - Wind correction and groundspeed sanity
  - Output formatting and totals
  - Error paths for invalid inputs

## Change Discipline

- Refactor in small steps and keep public behavior stable unless intentionally changed.
- Preserve CLI flags unless there is a strong reason to deprecate and document changes.
- When changing calculations, explain assumptions in code comments or tests.

## Navdata Rules

- Never hardcode navaid coordinates (VOR, NDB, fix, intersection, or any geographic point).
- VOR/NDB data must come from `navlog/navaids.py` backed by the `ourairports` package.
- Named intersections and enroute fixes require FAA NASR data; do not approximate with hand-typed coordinates.
- If a proper database source is not available for a navaid type, surface an explicit error or warning rather than silently seeding dummy values.
- This rule applies unless the user explicitly authorises an exception for a specific case.
