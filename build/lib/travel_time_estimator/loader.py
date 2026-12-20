"""Convenience helper to load an estimator using the bundled cleaned dataset."""

from pathlib import Path

from travel_time_estimator.config import EstimationConfig
from travel_time_estimator.constants import (
    DEFAULT_BUNDLED_SETTLEMENTS_PATH,
    DEFAULT_BUNDLED_STATIONS_PATH,
)
from travel_time_estimator.estimator import TravelTimeEstimator
from travel_time_estimator.providers.cleaned import (
    CleanedSettlementProvider,
    CleanedStationProvider,
)


def load_default_estimator(
    settlements_path: str | Path = DEFAULT_BUNDLED_SETTLEMENTS_PATH,
    stations_path: str | Path = DEFAULT_BUNDLED_STATIONS_PATH,
    config: EstimationConfig | None = None,
) -> TravelTimeEstimator:
    """Create a TravelTimeEstimator preloaded with the bundled cleaned CSVs.

    Args:
        settlements_path: Path to cleaned settlements.csv.
        stations_path: Path to cleaned stations.csv.
        config: Optional custom heuristic configuration.

    Returns:
        Ready-to-use TravelTimeEstimator instance.
    """
    settlements = CleanedSettlementProvider(settlements_path).load_settlements()
    stations = CleanedStationProvider(stations_path).load_stations()
    return TravelTimeEstimator(settlements, stations, config=config)
