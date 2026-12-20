"""GeoNames DE.txt providers for ADM4 municipalities and fallback stations."""

from pathlib import Path

from travel_time_estimator.constants import (
    GEONAMES_ADMIN1_COL,
    GEONAMES_ADMIN1_TO_STATE,
    GEONAMES_ADMIN4_COL,
    GEONAMES_ALT_NAMES_COL,
    GEONAMES_ASCII_COL,
    GEONAMES_CLASS_COL,
    GEONAMES_CODE_COL,
    GEONAMES_ID_COL,
    GEONAMES_LAT_COL,
    GEONAMES_LON_COL,
    GEONAMES_MIN_COLUMNS,
    GEONAMES_NAME_COL,
    GEONAMES_POPULATION_COL,
)
from travel_time_estimator.models import Settlement, Station, StationTier


def _parse_float(raw_value: str) -> float | None:
    """Parse a float or return None if the value is malformed."""
    try:
        return float(raw_value)
    except ValueError:
        return None


def _parse_int(raw_value: str) -> int:
    """Parse an integer population value, defaulting to zero."""
    try:
        return int(raw_value)
    except ValueError:
        return 0


def _strip_official_suffix(name: str) -> str:
    """Strip administrative suffixes after a comma (e.g. ', Landeshauptstadt')."""
    if "," in name:
        return name.split(",", maxsplit=1)[0].strip()
    return name.strip()


def _parse_alternate_names(ascii_name: str, alt_field: str) -> tuple[str, ...]:
    """Build a deduplicated tuple of useful lookup aliases for a settlement."""
    raw_names = [part.strip() for part in alt_field.split(",") if part.strip()]
    if ascii_name.strip():
        raw_names.append(_strip_official_suffix(ascii_name))
    # Skip purely numeric AGS aliases since ags_code is stored separately.
    filtered = [name for name in raw_names if not name.isdigit()]
    return tuple(dict.fromkeys(filtered))


def _parse_adm4_row(parts: list[str]) -> Settlement | None:
    """Parse a single GeoNames TSV row into a Settlement if it is ADM4."""
    if len(parts) < GEONAMES_MIN_COLUMNS:
        return None
    is_adm47 = parts[GEONAMES_CLASS_COL] == "A" and parts[GEONAMES_CODE_COL] == "ADM4"
    if not is_adm47:
        return None
    latitude = _parse_float(parts[GEONAMES_LAT_COL])
    longitude = _parse_float(parts[GEONAMES_LON_COL])
    if latitude is None or longitude is None:
        return None
    raw_name = parts[GEONAMES_NAME_COL].strip()
    admin1 = parts[GEONAMES_ADMIN1_COL].strip()
    return Settlement(
        settlement_id=parts[GEONAMES_ID_COL].strip(),
        name=raw_name,
        display_name=_strip_official_suffix(raw_name),
        latitude=latitude,
        longitude=longitude,
        state_code=GEONAMES_ADMIN1_TO_STATE.get(admin1, admin1),
        ags_code=parts[GEONAMES_ADMIN4_COL].strip(),
        population=_parse_int(parts[GEONAMES_POPULATION_COL].strip()),
        alternate_names=_parse_alternate_names(
            parts[GEONAMES_ASCII_COL], parts[GEONAMES_ALT_NAMES_COL]
        ),
    )


def _parse_station_row(parts: list[str]) -> Station | None:
    """Parse a GeoNames RSTN/RSTP row into a Station fallback record."""
    if len(parts) < GEONAMES_MIN_COLUMNS:
        return None
    feature_code = parts[GEONAMES_CODE_COL]
    if parts[GEONAMES_CLASS_COL] != "S" or feature_code not in ("RSTN", "RSTP"):
        return None
    latitude = _parse_float(parts[GEONAMES_LAT_COL])
    longitude = _parse_float(parts[GEONAMES_LON_COL])
    if latitude is None or longitude is None:
        return None
    tier = StationTier.REGIONAL if feature_code == "RSTN" else StationTier.LOCAL
    return Station(
        station_id=parts[GEONAMES_ID_COL].strip(),
        name=parts[GEONAMES_NAME_COL].strip(),
        latitude=latitude,
        longitude=longitude,
        tier=tier,
        traffic_type=feature_code,
    )


class GeoNamesSettlementProvider:
    """Loads German ADM4 municipalities (Gemeinden) from a GeoNames DE.txt dump."""

    def __init__(self, path: str | Path) -> None:
        """Initialize the provider with the path to DE.txt.

        Args:
            path: Filesystem path to an extracted GeoNames TSV dump.
        """
        self._path = Path(path)

    def load_settlements(self) -> list[Settlement]:
        """Parse and return all valid ADM4 settlements from DE.txt.

        Returns:
            List of Settlement instances.
        """
        settlements: list[Settlement] = []
        with self._path.open(encoding="utf-8") as handle:
            for line in handle:
                settlement = _parse_adm4_row(line.rstrip("\r\n").split("\t"))
                if settlement is not None:
                    settlements.append(settlement)
        return settlements


class GeoNamesStationProvider:
    """Fallback station loader using GeoNames RSTN and RSTP entries."""

    def __init__(self, path: str | Path) -> None:
        """Initialize the fallback provider with the path to DE.txt.

        Args:
            path: Filesystem path to an extracted GeoNames TSV dump.
        """
        self._path = Path(path)

    def load_stations(self) -> list[Station]:
        """Parse and return railway stations and halts from DE.txt.

        Returns:
            List of Station instances without DB long-distance tier metadata.
        """
        stations: list[Station] = []
        with self._path.open(encoding="utf-8") as handle:
            for line in handle:
                station = _parse_station_row(line.rstrip("\r\n").split("\t"))
                if station is not None:
                    stations.append(station)
        return stations
