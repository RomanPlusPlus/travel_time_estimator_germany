"""Compact cleaned CSV providers and exporter for self-contained distribution."""

import csv
from pathlib import Path

from travel_time_estimator.constants import (
    CLEANED_ALIAS_SEPARATOR,
    DEFAULT_BUNDLED_DATA_DIR,
    DEFAULT_DB_STATIONS_PATH,
    DEFAULT_GEONAMES_PATH,
    MAX_ALIAS_LENGTH,
)
from travel_time_estimator.lookup import normalize_name
from travel_time_estimator.models import Settlement, Station, StationTier
from travel_time_estimator.providers.db_stations import DbStationCsvProvider
from travel_time_estimator.providers.geonames import (
    GeoNamesSettlementProvider,
    GeoNamesStationProvider,
)

SETTLEMENT_COLUMNS = (
    "settlement_id",
    "official_name",
    "display_name",
    "latitude",
    "longitude",
    "state_code",
    "ags_code",
    "population",
    "alternate_names",
)

STATION_COLUMNS = (
    "station_id",
    "name",
    "latitude",
    "longitude",
    "tier",
    "traffic_type",
    "category",
)


def _is_latin_alias(alias: str) -> bool:
    """Return True for concise Latin-1 aliases suitable for German/English lookup."""
    stripped = alias.strip()
    if not stripped or len(stripped) > MAX_ALIAS_LENGTH or stripped.isdigit():
        return False
    return all(ord(char) < 256 for char in stripped)


def _clean_aliases(settlement: Settlement) -> tuple[str, ...]:
    """Drop non-Latin scripts and duplicates already covered by primary names."""
    seen_keys = {
        normalize_name(settlement.display_name),
        normalize_name(settlement.name),
    }
    cleaned: list[str] = []
    for alias in settlement.alternate_names:
        if not _is_latin_alias(alias):
            continue
        key = normalize_name(alias)
        if key not in seen_keys:
            seen_keys.add(key)
            cleaned.append(alias.strip())
    return tuple(cleaned)


def _write_settlements_csv(settlements: list[Settlement], path: Path) -> None:
    """Write deterministically sorted, trimmed settlements to UTF-8 CSV."""
    ordered = sorted(
        settlements, key=lambda item: (item.ags_code, item.settlement_id)
    )
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(SETTLEMENT_COLUMNS)
        for item in ordered:
            # Leave official_name blank when identical to display_name to stay compact.
            official = "" if item.name == item.display_name else item.name
            aliases = CLEANED_ALIAS_SEPARATOR.join(_clean_aliases(item))
            writer.writerow(
                (
                    item.settlement_id,
                    official,
                    item.display_name,
                    f"{item.latitude:.5f}",
                    f"{item.longitude:.5f}",
                    item.state_code,
                    item.ags_code,
                    item.population,
                    aliases,
                )
            )


def _write_stations_csv(stations: list[Station], path: Path) -> None:
    """Write deterministically sorted stations to UTF-8 CSV."""
    ordered = sorted(stations, key=lambda item: item.station_id)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(STATION_COLUMNS)
        for item in ordered:
            category = "" if item.category is None else str(item.category)
            writer.writerow(
                (
                    item.station_id,
                    item.name,
                    f"{item.latitude:.6f}",
                    f"{item.longitude:.6f}",
                    item.tier.value,
                    item.traffic_type,
                    category,
                )
            )


def export_cleaned_dataset(
    geonames_path: str | Path = DEFAULT_GEONAMES_PATH,
    stations_path: str | Path = DEFAULT_DB_STATIONS_PATH,
    output_dir: str | Path = DEFAULT_BUNDLED_DATA_DIR,
) -> tuple[Path, Path]:
    """Generate compact, git-friendly settlements.csv and stations.csv files.

    Falls back to GeoNames RSTN/RSTP stations if stations_path does not exist.

    Args:
        geonames_path: Path to raw extracted GeoNames DE.txt.
        stations_path: Path to raw DB Haltestellen CSV.
        output_dir: Directory where cleaned CSV files are written.

    Returns:
        Tuple of (settlements_csv_path, stations_csv_path).
    """
    settlements = GeoNamesSettlementProvider(geonames_path).load_settlements()
    station_file = Path(stations_path)
    if station_file.exists():
        stations = DbStationCsvProvider(station_file).load_stations()
    else:
        stations = GeoNamesStationProvider(geonames_path).load_stations()
    target_dir = Path(output_dir)
    target_dir.mkdir(parents=True, exist_ok=True)
    out_settlements = target_dir / "settlements.csv"
    out_stations = target_dir / "stations.csv"
    _write_settlements_csv(settlements, out_settlements)
    _write_stations_csv(stations, out_stations)
    return out_settlements, out_stations


class CleanedSettlementProvider:
    """Loads German municipalities from a cleaned settlements.csv file."""

    def __init__(self, path: str | Path) -> None:
        """Initialize the provider with the path to settlements.csv.

        Args:
            path: Filesystem path to the cleaned settlements CSV file.
        """
        self._path = Path(path)

    def load_settlements(self) -> list[Settlement]:
        """Parse and return all Settlement records from settlements.csv.

        Returns:
            List of Settlement instances.
        """
        settlements: list[Settlement] = []
        with self._path.open(encoding="utf-8", newline="") as handle:
            reader = csv.DictReader(handle)
            for row in reader:
                display_name = row["display_name"]
                official = row["official_name"] or display_name
                aliases = tuple(
                    alias
                    for alias in row["alternate_names"].split(CLEANED_ALIAS_SEPARATOR)
                    if alias
                )
                settlements.append(
                    Settlement(
                        settlement_id=row["settlement_id"],
                        name=official,
                        display_name=display_name,
                        latitude=float(row["latitude"]),
                        longitude=float(row["longitude"]),
                        state_code=row["state_code"],
                        ags_code=row["ags_code"],
                        population=int(row["population"]),
                        alternate_names=aliases,
                    )
                )
        return settlements


class CleanedStationProvider:
    """Loads railway stations from a cleaned stations.csv file."""

    def __init__(self, path: str | Path) -> None:
        """Initialize the provider with the path to stations.csv.

        Args:
            path: Filesystem path to the cleaned stations CSV file.
        """
        self._path = Path(path)

    def load_stations(self) -> list[Station]:
        """Parse and return all Station records from stations.csv.

        Returns:
            List of Station instances.
        """
        stations: list[Station] = []
        with self._path.open(encoding="utf-8", newline="") as handle:
            reader = csv.DictReader(handle)
            for row in reader:
                raw_category = row["category"]
                category = int(raw_category) if raw_category else None
                stations.append(
                    Station(
                        station_id=row["station_id"],
                        name=row["name"],
                        latitude=float(row["latitude"]),
                        longitude=float(row["longitude"]),
                        tier=StationTier(row["tier"]),
                        traffic_type=row["traffic_type"],
                        category=category,
                    )
                )
        return stations
