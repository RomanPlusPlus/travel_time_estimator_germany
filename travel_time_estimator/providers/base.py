"""Protocols defining swappable settlement and station data providers."""

from typing import Protocol

from travel_time_estimator.models import Settlement, Station


class SettlementProvider(Protocol):
    """Interface for loading settlements (e.g. GeoNames, Destatis, BKG)."""

    def load_settlements(self) -> list[Settlement]:
        """Load settlements from the underlying data source.

        Returns:
            List of parsed Settlement records.
        """


class StationProvider(Protocol):
    """Interface for loading railway stations (e.g. DB CSV, NeTEx, GeoNames)."""

    def load_stations(self) -> list[Station]:
        """Load railway stations from the underlying data source.

        Returns:
            List of parsed Station records.
        """
