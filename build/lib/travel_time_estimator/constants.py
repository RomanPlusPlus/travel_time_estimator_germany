"""Shared constants for datasets, geometry, and German administrative codes."""

from pathlib import Path

EARTH_RADIUS_KM = 6371.0088

GEONAMES_DE_ZIP_URL = "https://download.geonames.org/export/dump/DE.zip"
# Unofficial community mirror: Deutsche Bahn retired data.deutschebahn.com in March 2024.
# The file is parsed as CSV only (never executed). Data: (c) Deutsche Bahn AG, CC BY 4.0.
DB_STATIONS_MIRROR_URL = (
    "https://raw.githubusercontent.com/ratopi/haltestellendaten/master/"
    "D_Bahnhof_2017_09.csv"
)

DEFAULT_DATA_DIR = "data"
DEFAULT_GEONAMES_PATH = "data/DE.txt"
DEFAULT_DB_STATIONS_PATH = "data/db_haltestellen.csv"

DEFAULT_BUNDLED_DATA_DIR = Path(__file__).resolve().parent / "bundled_data"
DEFAULT_BUNDLED_SETTLEMENTS_PATH = DEFAULT_BUNDLED_DATA_DIR / "settlements.csv"
DEFAULT_BUNDLED_STATIONS_PATH = DEFAULT_BUNDLED_DATA_DIR / "stations.csv"
CLEANED_ALIAS_SEPARATOR = "|"
MAX_ALIAS_LENGTH = 60

# Verified directly against ADM1 rows in GeoNames DE.txt (261220_1842_STAGE_1_AI_1).
GEONAMES_ADMIN1_TO_STATE = {
    "01": "BW",
    "02": "BY",
    "03": "HB",
    "04": "HH",
    "05": "HE",
    "06": "NI",
    "07": "NW",
    "08": "RP",
    "09": "SL",
    "10": "SH",
    "11": "BB",
    "12": "MV",
    "13": "SN",
    "14": "ST",
    "15": "TH",
    "16": "BE",
}

# GeoNames TSV column indices from the official dump schema.
GEONAMES_ID_COL = 0
GEONAMES_NAME_COL = 1
GEONAMES_ASCII_COL = 2
GEONAMES_ALT_NAMES_COL = 3
GEONAMES_LAT_COL = 4
GEONAMES_LON_COL = 5
GEONAMES_CLASS_COL = 6
GEONAMES_CODE_COL = 7
GEONAMES_ADMIN1_COL = 10
GEONAMES_ADMIN4_COL = 13
GEONAMES_POPULATION_COL = 14
GEONAMES_MIN_COLUMNS = 15

# Spatial grid resolution in degrees (~11 km lat, ~7 km lon in Germany).
DEFAULT_GRID_CELL_DEGREES = 0.1
