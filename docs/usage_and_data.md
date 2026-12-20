# Usage, Data, and Development Guide

This document collects the technical details kept out of the main [README.md](../README.md).

## Detailed Behavior

- **Disambiguation**: duplicate municipality names (such as `Neustadt` or `Frankfurt`) raise `AmbiguousSettlementError` with matching candidates and two-letter state codes instead of guessing silently. Pass `origin_state="BY"` or `destination_state="HE"` to disambiguate.
- **Suggestions**: unknown names or dropped umlauts (such as `Nurnberg` for `Nürnberg`) raise `SettlementNotFoundError` with `"Did you mean: ...?"` suggestions (also available directly via `SettlementIndex.suggest()`).
- **Explanations**: every `TravelEstimate` includes `selection_reason` (plus `alternative_mode` and `alternative_minutes` when rail competes with `direct_bus`), printed as `Reason:` in the CLI and included in `--json` output.
- **Custom tuning**: pass a custom `EstimationConfig` (defined in `travel_time_estimator/config.py`) to `load_default_estimator(config=...)` or `TravelTimeEstimator(..., config=...)`.

### Heuristic Parameters

1. **Same municipality** (< 0.05 km): returns `0 min`.
2. **Station selection**: uses a stdlib grid index (`StationSpatialIndex`). For trips ≥ 50 km, if a long-distance (`FV`) hub lies within 5 km of the municipality centroid (`fv_hub_snap_km`), it snaps to that hub instead of an adjacent S-Bahn halt.
3. **Access legs**: walking (`4.5 km/h`) up to 2 km; local bus (`28 km/h` + 10 min wait) beyond 2 km, with a `1.25×` road detour factor.
4. **Rail leg**: applies a `1.22×` track detour factor, tier-aware cruise speed (`140 km/h` long direct `FV↔FV`, `130 km/h` long trunk + `18 min` feeder penalty per non-`FV` endpoint, `80–115 km/h` medium, `55 km/h` short), and boarding wait (`15/20/25 min`).
5. **Short-hop direct bus fallback**: for direct distances ≤ 25 km, compares rail against a direct bus ride and selects whichever is faster, recording the rejected option in `selection_reason`.

## Bundled Data

Compact, deterministically sorted UTF-8 CSV files (~1.1 MB total) are bundled in `travel_time_estimator/bundled_data/` so the library works offline with no downloads:

- `travel_time_estimator/bundled_data/settlements.csv` — **10,751** German *Gemeinden* derived from GeoNames `DE.zip` (`ADM4` rows, trimmed to Latin-1/German/English aliases).
- `travel_time_estimator/bundled_data/stations.csv` — **6,605** railway stations and halts derived from the Deutsche Bahn *Haltestellendaten* snapshot (`D_Bahnhof_2017_09.csv`: `348 FV`, `4,240 RV`, `2,017 nur DPN`).

Both files are licensed under CC BY 4.0, separately from the MIT-licensed code. Full attribution and a list of changes are in the "Data Sources & Attribution" section of the [README](../README.md#data-sources--attribution).

### Known Limitations

- The bundled station list is based on a 2017 snapshot and may omit newer stations or updated service tiers (for example, `Idar-Oberstein` appears as `local`).
- Straight-line heuristics do not account for time-of-day schedules, disruptions, or rail corridors routed via major hubs.
- Short trips between two `FV` hubs (such as `Nürnberg` ↔ `Erlangen`) currently use `short_rail_kmh = 55.0`, which can favor `direct_bus` over fast regional/ICE rail.

### Rebuilding the Bundled Dataset

Raw downloads in `data/` are gitignored. To refresh or rebuild the bundled CSVs:

```bash
# Download raw GeoNames DE.zip and DB Haltestellen CSV into data/
python3 -m travel_time_estimator.cli download

# Regenerate travel_time_estimator/bundled_data/*.csv (either command works)
python3 scripts/build_cleaned_dataset.py
python3 -m travel_time_estimator.cli build-dataset
```

> **Note on the station source:** Deutsche Bahn retired its original open-data portal (`data.deutschebahn.com`) in March 2024. The `download` command therefore fetches the 2017 station CSV from the unofficial community mirror [ratopi/haltestellendaten](https://github.com/ratopi/haltestellendaten) on GitHub. The file is only parsed as CSV data and never executed, but you should still review it if you rely on the mirror. Current official station data is published on [Mobilithek](https://mobilithek.info/).

Pass `--geonames` / `--stations` to `stats` or `estimate` to override with raw files in `data/`. All data loaders implement `SettlementProvider` / `StationProvider` in `travel_time_estimator/providers/base.py`, so newer sources (such as Mobilithek OpenStation NeTEx or DELFI GTFS) can be plugged in without changing the estimator.

## Testing

```bash
python3 -m unittest discover -s tests -v
```

- Unit tests use compact fixtures in `tests/sample_data/` and offline local URLs (`tests/test_downloader.py`).
- `tests/test_cleaned_data.py` verifies deterministic export, alias trimming, round-trip fidelity, and the bundled dataset.
- `tests/test_real_data_integration.py` validates accuracy against raw downloads in `data/` and skips automatically if `data/` is absent.
- Optional coverage check (if `coverage` is installed): `python3 -m coverage run -m unittest discover -s tests && python3 -m coverage report -m`.

## Project Structure

- `travel_time_estimator/bundled_data/`: Self-contained cleaned CSV datasets.
- `travel_time_estimator/constants.py`: URLs, default paths, column indices, state codes.
- `travel_time_estimator/config.py`: Tunable `EstimationConfig` heuristic parameters.
- `travel_time_estimator/models.py`: Dataclasses (`Settlement`, `Station`, `TravelEstimate`).
- `travel_time_estimator/geo.py`: `haversine_km` and `StationSpatialIndex`.
- `travel_time_estimator/lookup.py`: Name normalization, alias search, disambiguation, and suggestions.
- `travel_time_estimator/scoring.py`: Pure leg-scoring and explanation-formatting helpers.
- `travel_time_estimator/estimator.py`: `TravelTimeEstimator` heuristic engine.
- `travel_time_estimator/loader.py`: `load_default_estimator()` convenience loader.
- `travel_time_estimator/providers/`: Swappable GeoNames, DB CSV, cleaned CSV, and download modules.
- `travel_time_estimator/cli.py`: `download`, `build-dataset`, `stats`, and `estimate` CLI commands.
- `scripts/build_cleaned_dataset.py`: Standalone script to regenerate bundled CSVs.
- `docs/design_decisions.md`: Design decision log.
