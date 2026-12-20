"""Download helpers for GeoNames DE.zip and the DB Haltestellen CSV mirror."""

from pathlib import Path
from urllib.request import urlretrieve
import zipfile

from travel_time_estimator.constants import (
    DB_STATIONS_MIRROR_URL,
    DEFAULT_DATA_DIR,
    GEONAMES_DE_ZIP_URL,
)


def download_geonames(
    data_dir: str | Path = DEFAULT_DATA_DIR,
    url: str = GEONAMES_DE_ZIP_URL,
) -> Path:
    """Download GeoNames DE.zip and extract DE.txt into data_dir.

    Args:
        data_dir: Directory where DE.zip and DE.txt are stored.
        url: Download URL for GeoNames DE.zip.

    Returns:
        Path to the extracted DE.txt file.
    """
    target_dir = Path(data_dir)
    target_dir.mkdir(parents=True, exist_ok=True)
    zip_path = target_dir / "DE.zip"
    urlretrieve(url, zip_path)
    with zipfile.ZipFile(zip_path) as archive:
        archive.extract("DE.txt", path=target_dir)
    return target_dir / "DE.txt"


def download_db_stations(
    data_dir: str | Path = DEFAULT_DATA_DIR,
    url: str = DB_STATIONS_MIRROR_URL,
) -> Path:
    """Download the DB Haltestellen CSV snapshot into data_dir.

    Args:
        data_dir: Directory where db_haltestellen.csv is saved.
        url: Download URL for the station CSV.

    Returns:
        Path to the downloaded CSV file.
    """
    target_dir = Path(data_dir)
    target_dir.mkdir(parents=True, exist_ok=True)
    csv_path = target_dir / "db_haltestellen.csv"
    urlretrieve(url, csv_path)
    return csv_path
