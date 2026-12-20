# STAGE 6 — Offline Rail Graph Routing (DELFI GTFS)

**Status:** PLANNED 2026-12-20 — drafted as a future stage; not started.

## Problem

Geometric heuristics (`STAGE_5`) cannot capture true railway topology, mountain/river barriers, real regional line connections to specific `FV` hubs, or service frequency differences between major ICE hubs and minor `FV` stops.

## Proposed Approach

Use an offline snapshot of **DELFI GTFS** (via `gtfs.de` or Mobilithek) to build a compact, zero-dependency bundled rail (and optionally regional bus) graph that stays pure-Python stdlib at runtime.

### Sub-stages

1. **STAGE_6A — Data Acquisition & Graph Builder (`scripts/build_rail_graph.py`)**
   - Download DELFI GTFS zip into `data/` (gitignored).
   - Filter to rail `route_type` values first (`100–109` / ICE, IC, RE, RB, S-Bahn); keep bus lines optional for a later pass to keep bundle size small.
   - Aggregate `stop_times.txt` + `trips.txt` + `routes.txt` into directed stop-to-stop edges with:
     - `from_stop_id`, `to_stop_id`
     - `median_minutes` (typical scheduled segment duration)
     - `service_class` (`long_distance`, `regional`, `local`)
     - `daily_departures` (for headway-based wait time estimates: `wait ≈ 60 / (2 * departures_per_hour)`, capped reasonably)
   - Match GTFS stops to existing `stations.csv` IDs (via normalized name + proximity or EVA/IBNR ID if present in GTFS `stop_id` / `stop_desc`).
   - Export compact, deterministic UTF-8 CSV(s) under `travel_time_estimator/bundled_data/`:
     - `rail_edges.csv` (check size target: ideally < 5 MB uncompressed; compress or prune S-Bahn duplicates if needed).
     - Record dataset date and license attribution (CC BY 4.0) in `README.md`.

2. **STAGE_6B — Graph Router (`travel_time_estimator/graph_router.py`)**
   - Pure-stdlib Dijkstra / A* (using `heapq`) over the bundled `rail_edges.csv`.
   - Start from the `k` nearest graph nodes to origin and destination (using `access_minutes()` from `scoring.py`).
   - Apply transfer penalties when switching `service_class` or edge line groups, plus headway-based initial wait time from `daily_departures`.
   - Emit the same `TravelEstimate` + `route_steps` structure introduced in `STAGE_5`.

3. **STAGE_6C — Calibration, Fallback & Integration**
   - Keep `STAGE_5` heuristic as automatic fallback when a station is missing from the graph or the graph dataset is not loaded.
   - Benchmark accuracy against a sample of 30–50 real DB journeys (major cities, medium regional trips, rural villages with 1–2 transfers).
   - Target narrowing typical error from ±30–50% down to ±15–25%.

## Risks & Open Questions

- **Bundle size:** full Germany GTFS includes hundreds of thousands of bus stops; restrict `rail_edges.csv` to rail first, and measure exact compressed/uncompressed size before committing.
- **Station ID matching:** GTFS stop IDs may not match legacy `D_Bahnhof_2017_09.csv` IDs verbatim; consider migrating `stations.csv` directly to DELFI GTFS stops in the same pass.
- **Transfer modeling:** simple edge weights underestimate missed-connection risk for low-frequency rural lines; headway-aware transfer penalty (`max(min_transfer, headway/2)`) is recommended.
- **Maintenance:** GTFS schedules drift slightly over time; document a repeatable `build-graph` CLI command so the snapshot can be refreshed yearly.

## Scenario Stress Test (to verify before coding)

1. Disconnected island / border station in `stations.csv` not in GTFS → falls back cleanly to `STAGE_5` heuristic.
2. Village served by an `RB` line pointing to a non-nearest `FV` hub → graph routes through the *real* connecting hub instead of the geometrically closest one.
3. High-frequency `ICE` corridor vs 2-hour `IC` stop → headway-weighted wait favors the frequent hub.
4. Overnight/maintenance-only trips in GTFS → filter to a representative weekday (e.g. Wednesday) and use median durations.
5. Runtime performance → single Dijkstra query on ~6k rail nodes should finish in < 50 ms in pure Python.
