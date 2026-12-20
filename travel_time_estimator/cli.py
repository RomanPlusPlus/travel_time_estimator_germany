"""Command-line interface for downloading data, building CSVs, and estimating."""

import argparse
from collections import Counter
import json
from pathlib import Path
import sys

from travel_time_estimator.constants import (
    DEFAULT_BUNDLED_DATA_DIR,
    DEFAULT_BUNDLED_SETTLEMENTS_PATH,
    DEFAULT_BUNDLED_STATIONS_PATH,
    DEFAULT_DATA_DIR,
    DEFAULT_DB_STATIONS_PATH,
    DEFAULT_GEONAMES_PATH,
)
from travel_time_estimator.estimator import TravelTimeEstimator
from travel_time_estimator.lookup import (
    AmbiguousSettlementError,
    SettlementNotFoundError,
)
from travel_time_estimator.models import Settlement, Station, TravelEstimate
from travel_time_estimator.providers.cleaned import (
    CleanedSettlementProvider,
    CleanedStationProvider,
    export_cleaned_dataset,
)
from travel_time_estimator.providers.db_stations import DbStationCsvProvider
from travel_time_estimator.providers.downloader import (
    download_db_stations,
    download_geonames,
)
from travel_time_estimator.providers.geonames import (
    GeoNamesSettlementProvider,
    GeoNamesStationProvider,
)


def _load_data(
    geonames_path: str | None, stations_path: str | None
) -> tuple[list[Settlement], list[Station]]:
    """Load bundled cleaned CSVs by default, or raw files when flags are passed."""
    using_custom7 = geonames_path is not None or stations_path is not None
    if not using_custom7 and DEFAULT_BUNDLED_SETTLEMENTS_PATH.exists():
        settlements = CleanedSettlementProvider(
            DEFAULT_BUNDLED_SETTLEMENTS_PATH
        ).load_settlements()
        stations = CleanedStationProvider(DEFAULT_BUNDLED_STATIONS_PATH).load_stations()
        return settlements, stations
    raw_geonames = geonames_path or DEFAULT_GEONAMES_PATH
    raw_stations = Path(stations_path or DEFAULT_DB_STATIONS_PATH)
    settlements = GeoNamesSettlementProvider(raw_geonames).load_settlements()
    if raw_stations.exists():
        stations = DbStationCsvProvider(raw_stations).load_stations()
    else:
        stations = GeoNamesStationProvider(raw_geonames).load_stations()
    return settlements, stations


def _format_minutes(minutes: float) -> str:
    """Format minutes as a human-readable duration such as '4h 12m (252 min)'."""
    rounded = round(minutes)
    hours, rem = divmod(rounded, 60)
    if hours > 0:
        return f"{hours}h {rem:02d}m ({minutes:.1f} min)"
    return f"{minutes:.1f} min"


def _print_estimate(estimate: TravelEstimate) -> None:
    """Print a readable summary of a travel-time estimate."""
    print(
        f"{estimate.origin.display_name} ({estimate.origin.state_code}) -> "
        f"{estimate.destination.display_name} ({estimate.destination.state_code})"
    )
    print(f"Mode: {estimate.mode}")
    print(f"Estimated time: {_format_minutes(estimate.total_minutes)}")
    print(f"Direct distance: {estimate.direct_distance_km:.1f} km")
    if estimate.origin_station and estimate.destination_station:
        print(
            f"Origin station: {estimate.origin_station.name} "
            f"[{estimate.origin_station.tier.value}, {estimate.origin_access_km:.1f} km]"
        )
        print(
            f"Destination station: {estimate.destination_station.name} "
            f"[{estimate.destination_station.tier.value}, {estimate.destination_access_km:.1f} km]"
        )
    legs = estimate.legs
    print(
        "Breakdown (min): "
        f"access_in={legs.origin_access_minutes:.1f}, "
        f"wait={legs.wait_minutes:.1f}, "
        f"rail={legs.rail_minutes:.1f}, "
        f"transfer={legs.transfer_minutes:.1f}, "
        f"access_out={legs.destination_access_minutes:.1f}, "
        f"direct_bus={legs.direct_bus_minutes:.1f}"
    )
    if estimate.route_steps:
        summary = " -> ".join(
            f"{step.kind} ({step.minutes:.1f} min)" for step in estimate.route_steps
        )
        print(f"Route: {summary}")
    if estimate.selection_reason:
        print(f"Reason: {estimate.selection_reason}")


def _add_dataset_args(parser: argparse.ArgumentParser) -> None:
    """Register optional raw-dataset override arguments on a subcommand parser."""
    parser.add_argument(
        "--geonames",
        default=None,
        help="Optional override path to extracted GeoNames DE.txt file.",
    )
    parser.add_argument(
        "--stations",
        default=None,
        help="Optional override path to DB Haltestellen CSV file.",
    )


def _build_parser() -> argparse.ArgumentParser:
    """Construct the CLI argument parser with all subcommands."""
    parser = argparse.ArgumentParser(
        prog="travel-time-estimator",
        description="Estimate public-transport travel times between German Gemeinden.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    dl_parser = subparsers.add_parser("download", help="Download open German datasets.")
    dl_parser.add_argument("--data-dir", default=DEFAULT_DATA_DIR)

    build_parser = subparsers.add_parser(
        "build-dataset", help="Generate compact bundled CSVs from raw data/."
    )
    build_parser.add_argument("--geonames", default=DEFAULT_GEONAMES_PATH)
    build_parser.add_argument("--stations", default=DEFAULT_DB_STATIONS_PATH)
    build_parser.add_argument("--output-dir", default=str(DEFAULT_BUNDLED_DATA_DIR))

    est_parser = subparsers.add_parser("estimate", help="Estimate travel time.")
    est_parser.add_argument("origin", help="Origin settlement name or alias.")
    est_parser.add_argument("destination", help="Destination settlement name or alias.")
    est_parser.add_argument("--origin-state", help="Two-letter state code for origin.")
    est_parser.add_argument(
        "--destination-state", help="Two-letter state code for destination."
    )
    est_parser.add_argument("--json", action="store_true", help="Emit JSON output.")
    _add_dataset_args(est_parser)

    stats_parser = subparsers.add_parser("stats", help="Show loaded dataset counts.")
    _add_dataset_args(stats_parser)
    return parser


def _handle_download(data_dir: str) -> int:
    """Download GeoNames DE.zip and DB Haltestellen CSV snapshot."""
    geonames_path = download_geonames(data_dir)
    stations_path = download_db_stations(data_dir)
    print(f"Downloaded GeoNames: {geonames_path}")
    print(f"Downloaded DB stations: {stations_path}")
    return 0


def _handle_build_dataset(args: argparse.Namespace) -> int:
    """Build compact bundled CSV files from raw dataset downloads."""
    settlements_path, stations_path = export_cleaned_dataset(
        geonames_path=args.geonames,
        stations_path=args.stations,
        output_dir=args.output_dir,
    )
    print(f"Wrote {settlements_path} ({settlements_path.stat().st_size / 1024:.1f} KB)")
    print(f"Wrote {stations_path} ({stations_path.stat().st_size / 1024:.1f} KB)")
    return 0


def _handle_stats(args: argparse.Namespace) -> int:
    """Load datasets and print summary counts by station tier."""
    settlements, stations = _load_data(args.geonames, args.stations)
    tier_counts = Counter(station.tier.value for station in stations)
    print(f"Settlements: {len(settlements)}")
    print(f"Stations: {len(stations)}")
    for tier, count in sorted(tier_counts.items()):
        print(f"  {tier}: {count}")
    return 0


def _format_cli_ambiguous_error(
    exc: AmbiguousSettlementError, args: argparse.Namespace
) -> str:
    """Replace generic ambiguous-settlement examples with actual CLI arguments."""
    base_lines = [
        line
        for line in str(exc).splitlines()
        if not line.startswith("Example CLI:") and not line.startswith("Example Python:")
    ]
    sample_name = (
        exc.candidates[0].name
        if exc.candidates[0].name
        else exc.candidates[0].display_name
    )
    sample_state = exc.candidates[0].state_code
    is_origin7 = exc.query == args.origin
    origin_text = sample_name if is_origin7 else args.origin
    dest_text = args.destination if is_origin7 else sample_name
    state_flag = "--origin-state" if is_origin7 else "--destination-state"
    py_arg = "origin_state" if is_origin7 else "destination_state"
    extra_flag = ""
    if is_origin7 and args.destination_state:
        extra_flag = f" --destination-state {args.destination_state}"
    elif not is_origin7 and args.origin_state:
        extra_flag = f" --origin-state {args.origin_state}"
    base_lines.append(
        f'Example CLI: python3 -m travel_time_estimator.cli estimate '
        f'"{origin_text}" "{dest_text}" {state_flag} {sample_state}{extra_flag}'
    )
    base_lines.append(
        f'Example Python: estimator.estimate_by_name("{origin_text}", '
        f'"{dest_text}", {py_arg}="{sample_state}")'
    )
    return "\n".join(base_lines)


def _handle_estimate(args: argparse.Namespace) -> int:
    """Resolve settlements and print the estimated travel time."""
    settlements, stations = _load_data(args.geonames, args.stations)
    estimator = TravelTimeEstimator(settlements, stations)
    try:
        estimate = estimator.estimate_by_name(
            args.origin,
            args.destination,
            origin_state=args.origin_state,
            destination_state=args.destination_state,
        )
    except AmbiguousSettlementError as exc:
        print(f"Error: {_format_cli_ambiguous_error(exc, args)}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(estimate.to_dict(), ensure_ascii=False, indent=2))
    else:
        _print_estimate(estimate)
    return 0


def main(argv: list[str] | None = None) -> int:
    """Entry point for the travel-time-estimator CLI.

    Args:
        argv: Optional list of CLI arguments (defaults to sys.argv[1:]).

    Returns:
        Process exit code (0 on success, non-zero on error).
    """
    args = _build_parser().parse_args(argv)
    try:
        if args.command == "download":
            return _handle_download(args.data_dir)
        if args.command == "build-dataset":
            return _handle_build_dataset(args)
        if args.command == "stats":
            return _handle_stats(args)
        return _handle_estimate(args)
    except (SettlementNotFoundError, AmbiguousSettlementError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
