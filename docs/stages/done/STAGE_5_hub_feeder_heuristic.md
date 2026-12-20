# STAGE 5 — Explicit `FV` Hub → Feeder Heuristic

**Status:** DONE 2026-12-20 — implemented and verified with unit + real-data integration tests (63 passing).

## Goal

Replace the single-speed blended rail approximation for trips `>= medium_distance_km` (50 km) with an explicit, zero-dependency heuristic that evaluates candidate `FV` hub + feeder routes (and direct-to-`FV` bus access) and picks the fastest one.

## Design Decisions

- `261220_2239_STAGE_5_UD_1`: Implement explicit `FV` hub → regional feeder → bus heuristic using the existing bundled `stations.csv` (no new external datasets or dependencies).
- `261220_2239_STAGE_5_AI_1`: Keep the direct non-`FV` single-leg candidate alongside `FV`-hub candidates so fast regional corridors are not forced through an out-of-the-way hub.
- `261220_2239_STAGE_5_AI_2`: Expose the chosen leg sequence via `TravelEstimate.route_steps: tuple[RouteStep, ...]` while keeping existing fields (`legs`, `origin_station`, `destination_station`, `to_dict()`) backward compatible.
- `261220_2239_STAGE_5_AI_3`: When using an explicit `FV` hub route with a feeder, charge initial boarding wait based on the entry station tier (where the passenger boards), and charge `feeder_transfer_minutes` at each `FV` ↔ feeder transfer — avoiding double-counting a rural destination's wait time.

## Config Parameters

Added to `EstimationConfig`:
- `fv_hub_candidates_k: int = 3`
- `fv_hub_search_km: float = 80.0`
- `feeder_rail_kmh: float = 65.0`
- `feeder_detour_factor: float = 1.35`

## Modules Touched

- `travel_time_estimator/geo.py`: add `StationSpatialIndex.find_k_nearest()`.
- `travel_time_estimator/config.py`: add feeder/hub search config fields.
- `travel_time_estimator/models.py`: add `RouteStep` and `TravelEstimate.route_steps`.
- `travel_time_estimator/hub_routing.py`: new module for candidate generation and scoring.
- `travel_time_estimator/estimator.py`: delegate medium/long rail estimation to `hub_routing.py`.
- `travel_time_estimator/cli.py`: display `Route:` line for multi-leg estimates.

## Stress-Test Scenarios

1. Village 15 km from an `FV` hub with a `local` halt 2 km away: compare `FV → bus (15 km)` vs `FV → transfer → local rail (13 km) → walk (2 km)` and pick the faster.
2. Backtracking trap: nearest `FV` hub lies past the destination; checking `k=3` nearest `FV` hubs picks a hub before the destination if total time is lower.
3. Two major cities (`FV` to `FV`): snaps to `FV` hubs within 5 km, zero feeder legs, zero transfer penalty.
4. Village → village across Germany: evaluates `RV → FV → FV → RV` alongside direct-to-`FV` bus options.
5. Medium trip (60 km) on a direct `RV` corridor: direct `RV → RV` beats detouring via an `FV` hub + transfers.
6. Synthetic dataset with no `FV` stations: cleanly falls back to single-leg estimation.

## Verification

- Unit tests in `tests/test_hub_routing.py` and `tests/test_geo.py`.
- Full test suite (`python3 -m unittest discover -s tests`) green, including `test_real_data_integration.py`.
- Fresh-context sanity check via CLI on representative German routes.
