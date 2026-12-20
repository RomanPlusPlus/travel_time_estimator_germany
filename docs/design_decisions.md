# Design Decisions

Why the project is built the way it is. Each entry has a stable ID (`YYMMDD_HHMM_<scope>_<UD|AI>_<n>`; `UD` = decided with the maintainer, `AI` = decided by the AI coding assistant) so it can be referenced from code and docs.

## Decisions

- `261220_1709_STAGE_1_UD_1`: Estimate travel time with a simple heuristic (coordinates + nearest station + station service tier) instead of full timetable routing, cover German *Gemeinden* (~10.8k municipalities), and target ±30–50% accuracy.
- `261220_1710_STAGE_1_UD_2`: Use real open datasets (GeoNames `DE.zip` and DB station CSV) in `data/`, kept out of git via `.gitignore`, with compact fixtures in `tests/sample_data/` for deterministic unit tests.
- `261220_1842_STAGE_1_AI_1`: Use GeoNames `DE.txt` `ADM4` rows (10,751 municipalities) with verified `admin1_code` -> two-letter state mapping, stripping administrative suffixes after `,` (e.g. `München, Landeshauptstadt` -> `München`) while indexing `alternatenames` (`Munich`, `Muenchen`, etc.).
- `261220_1842_STAGE_1_AI_2`: Because Deutsche Bahn retired `data.deutschebahn.com` in March 2024, use the mirrored `D_Bahnhof_2017_09.csv` snapshot (`FV` / `RV` / `nur DPN`, 6,605 stations) behind the swappable `StationProvider` protocol, with GeoNames `RSTN`/`RSTP` as offline/fallback provider.
- `261220_1842_STAGE_1_AI_3`: Zero external runtime dependencies (Python 3.12+ stdlib only), using a custom degree-grid `StationSpatialIndex` so ~6.6k stations query in microseconds without requiring `scipy`.
- `261220_1845_STAGE_1_AI_4`: Snap city-center centroids to the nearest `LONG_DISTANCE` (`FV`) station within `fv_hub_snap_km` (5 km) for trips ≥ 50 km. Without this, major cities (Berlin, München, Hamburg, Frankfurt, Leipzig) matched underground S-Bahn `RV` halts (~0.3 km away) and incurred spurious 18–36 minute rural feeder penalties.
- `261220_1845_STAGE_1_AI_5`: Raise `AmbiguousSettlementError` on duplicate municipality names without state disambiguation rather than silently guessing the largest city.
- `261220_2053_STAGE_2_UD_1`: Commit a cleaned, self-contained dataset (`travel_time_estimator/bundled_data/settlements.csv` and `stations.csv`, ~1.1 MB plain UTF-8 CSV) while keeping raw downloads in `data/` gitignored.
- `261220_2053_STAGE_2_AI_1`: Use plain deterministically sorted UTF-8 CSVs (instead of gzip/binary) for readable git diffs, trim non-Latin/numeric/redundant aliases via `normalize_name`, omit duplicate `official_name`, and bundle them under `travel_time_estimator/bundled_data/` so package installation ships them automatically.
- `261220_2053_STAGE_2_AI_2`: Expose regeneration via both `scripts/build_cleaned_dataset.py` and `travel_time_estimator.cli build-dataset` sharing `export_cleaned_dataset()`, and default CLI/`load_default_estimator()` to the bundled dataset.
- `261220_2103_STAGE_3_AI_1`: Extract pure leg-scoring and explanation formatters into `travel_time_estimator/scoring.py` (keeping `estimator.py` well below 300 lines) and include `selection_reason`, `alternative_mode`, and `alternative_minutes` on `TravelEstimate` and CLI/JSON output so mode choices are transparent.
- `261220_2103_STAGE_3_AI_2`: Add `fold_umlauts_plain()` (`ü->u`, `ö->o`, `ä->a`, `ß->ss`) plus stdlib `difflib.get_close_matches` in `SettlementIndex.suggest()`, surfacing "Did you mean: ..." on `SettlementNotFoundError` without silently auto-correcting lookups.
- `261220_2134_STAGE_4_UD_1`: Release the source code under the MIT License, while the bundled data keeps its original CC BY 4.0 license, with attribution and a list of changes at the end of `README.md`.
- `261220_2134_STAGE_4_AI_1`: Use the generic copyright holder "travel_time_estimator contributors" in `LICENSE` instead of a personal name, and declare the license via the SPDX `license` string (`setuptools>=77`).
- `261220_2239_STAGE_5_UD_1`: Implement an explicit `FV` hub → regional feeder → bus heuristic using the existing bundled `stations.csv` (no new external datasets or runtime dependencies), and draft `STAGE_6_rail_graph_routing.md` for future DELFI GTFS graph routing.
- `261220_2239_STAGE_5_AI_1`: Keep direct non-`FV` single-leg candidates alongside `FV`-hub candidates so fast regional corridors are not forced through an out-of-the-way hub; on long-distance trips where an `FV` network exists, price non-`FV` direct candidates honestly at `medium_regional_rail_kmh` with transfer penalties per non-`FV` endpoint.
- `261220_2239_STAGE_5_AI_2`: Expose the chosen leg sequence via `TravelEstimate.route_steps: tuple[RouteStep, ...]` while keeping all existing fields and `to_dict()` keys backward compatible.
- `261220_2239_STAGE_5_AI_3`: On explicit hub-and-feeder routes, charge initial boarding wait based on the entry station tier (where the passenger boards) and `feeder_transfer_minutes` at each `FV` ↔ feeder transfer, avoiding double-counting a rural destination's wait time.
- `261220_2305_STAGE_5_UD_2`: Add a configurable stepwise long-distance transfer buffer (`distance_transfer_penalty_minutes = 20.0` per full `distance_transfer_step_km = 150.0` km on the trunk rail leg) because reference DB times were too optimistic in practice; set either field to `0` to disable.

## Known Limitations / Future Calibration Ideas

- The `D_Bahnhof_2017_09.csv` snapshot predates post-2017 stations and marks `Idar-Oberstein` as `local` (`nur DPN`) in the legacy export; migrating to Mobilithek OpenStation (NeTEx) or DELFI GTFS would fix station metadata and enable timetable-based calibration.
- `Berlin Ostbahnhof` is slightly closer (2.0 km) to GeoNames' `Berlin` centroid than `Berlin Hbf` (3.0 km), which is still an `FV` hub and accurate enough for ±30% estimates.
- Adding a station-distance check weighted against `FV` frequency / DB station category (1–7) and calibrating speeds/penalties against a sample of real DELFI GTFS trips are natural next stages.
