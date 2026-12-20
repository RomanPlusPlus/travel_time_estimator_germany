#!/usr/bin/env python3
"""Generate the compact bundled CSV dataset from raw files in data/."""

import argparse
from pathlib import Path
import sys

# Allow running directly as `python3 scripts/build_cleaned_dataset.py`.
REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from travel_time_estimator.constants import (  # noqa: E402
    DEFAULT_BUNDLED_DATA_DIR,
    DEFAULT_DB_STATIONS_PATH,
    DEFAULT_GEONAMES_PATH,
)
from travel_time_estimator.providers.cleaned import (  # noqa: E402
    export_cleaned_dataset,
)


def _format_kb(path: Path) -> str:
    """Format a file size in kilobytes for summary output."""
    return f"{path.stat().st_size / 1024:.1f} KB"


def main() -> int:
    """Build cleaned settlements.csv and stations.csv and print size stats."""
    parser = argparse.ArgumentParser(
        description="Build compact bundled CSV datasets from raw downloads."
    )
    parser.add_argument("--geonames", default=DEFAULT_GEONAMES_PATH)
    parser.add_argument("--stations", default=DEFAULT_DB_STATIONS_PATH)
    parser.add_argument("--output-dir", default=str(DEFAULT_BUNDLED_DATA_DIR))
    args = parser.parse_args()

    out_settlements, out_stations = export_cleaned_dataset(
        geonames_path=args.geonames,
        stations_path=args.stations,
        output_dir=args.output_dir,
    )
    print(f"Wrote {out_settlements} ({_format_kb(out_settlements)})")
    print(f"Wrote {out_stations} ({_format_kb(out_stations)})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
