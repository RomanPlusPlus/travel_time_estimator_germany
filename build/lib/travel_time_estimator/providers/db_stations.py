"""DB Haltestellen CSV station provider supporting traffic tiers and categories."""

import csv
from pathlib import Path

from travel_time_estimator.models import Station, StationTier


def _parse_german_float(raw_value: str) -> float | None:
    """Parse a decimal number accepting either comma or dot decimal separators."""
    cleaned = raw_value.strip().replace(",", ".")
    if not cleaned:
        return None
    try:
        return float(cleaned)
    except ValueError:
        return None


def _parse_optional_int(raw_value: str) -> int | None:
    """Parse an optional integer station category."""
    cleaned = raw_value.strip()
    if not cleaned:
        return None
    try:
        return int(cleaned)
    except ValueError:
        return None


def _map_station_tier(traffic_type: str, category: int | None) -> StationTier:
    """Map DB VERKEHR labels (or numeric category 1-7) to a StationTier."""
    normalized = traffic_type.strip().upper()
    if normalized == "FV":
        return StationTier.LONG_DISTANCE
    if normalized == "RV":
        return StationTier.REGIONAL
    if normalized == "NUR DPN":
        return StationTier.LOCAL
    if category is not None and category <= 2:
        return StationTier.LONG_DISTANCE
    if category is not None and category >= 6:
        return StationTier.LOCAL
    return StationTier.REGIONAL


def _parse_station_dict(row: dict[str, str]) -> Station | None:
    """Convert a CSV row dictionary into a Station, skipping malformed entries."""
    lat_raw = row.get("BREITE") or row.get("LATITUDE") or ""
    lon_raw = row.get("LAENGE") or row.get("LONGITUDE") or ""
    latitude = _parse_german_float(lat_raw)
    longitude = _parse_german_float(lon_raw)
    if latitude is None or longitude is None:
        return None
    station_id = (row.get("EVA_NR") or row.get("STATION_ID") or "").strip()
    name = (row.get("NAME") or "").strip()
    if not station_id or not name:
        return None
    traffic_type = (row.get("VERKEHR") or "").strip()
    category = _parse_optional_int(row.get("KATEGORIE") or row.get("CATEGORY") or "")
    return Station(
        station_id=station_id,
        name=name,
        latitude=latitude,
        longitude=longitude,
        tier=_map_station_tier(traffic_type, category),
        traffic_type=traffic_type,
        category=category,
    )


class DbStationCsvProvider:
    """Loads German rail stations from a semicolon-delimited DB Haltestellen CSV."""

    def __init__(self, path: str | Path, delimiter: str = ";") -> None:
        """Initialize the provider with a CSV file path.

        Args:
            path: Filesystem path to the DB Haltestellen CSV file.
            delimiter: Field delimiter used in the CSV file (default ';').
        """
        self._path = Path(path)
        self._delimiter = delimiter

    def load_stations(self) -> list[Station]:
        """Parse and return all valid railway stations from the CSV file.

        Returns:
            List of Station records with assigned service tiers.
        """
        stations: list[Station] = []
        # utf-8-sig handles the BOM present in official DB CSV exports.
        with self._path.open(encoding="utf-8-sig", newline="") as handle:
            reader = csv.DictReader(handle, delimiter=self._delimiter)
            for row in reader:
                station = _parse_station_dict(row)
                if station is not None:
                    stations.append(station)
        return stations
