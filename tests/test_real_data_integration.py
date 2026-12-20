"""Integration tests against real downloaded German datasets in data/."""

from pathlib import Path
import unittest

from travel_time_estimator.constants import (
    DEFAULT_DB_STATIONS_PATH,
    DEFAULT_GEONAMES_PATH,
)
from travel_time_estimator.estimator import TravelTimeEstimator
from travel_time_estimator.providers.db_stations import DbStationCsvProvider
from travel_time_estimator.providers.geonames import GeoNamesSettlementProvider

# Approximate real door-to-door DB travel times (minutes) used as ±50% sanity bounds.
REFERENCE_ROUTES = [
    ("Berlin", "München", 270.0),
    ("Berlin", "Hamburg", 145.0),
    ("Frankfurt am Main", "München", 230.0),
    ("Köln", "Frankfurt am Main", 95.0),
    ("Hamburg", "München", 360.0),
    ("Leipzig", "Dresden", 95.0),
    ("Flensburg", "Garmisch-Partenkirchen", 580.0),
]


def is_real_data_present() -> bool:
    """Return True when real downloaded dataset files exist locally."""
    return Path(DEFAULT_GEONAMES_PATH).exists() and Path(DEFAULT_DB_STATIONS_PATH).exists()


@unittest.skipUnless(is_real_data_present(), "Real datasets not downloaded in data/")
class TestRealDataIntegration(unittest.TestCase):
    """Sanity-checks loading speed and accuracy on all German Gemeinden."""

    @classmethod
    def setUpClass(cls) -> None:
        settlements = GeoNamesSettlementProvider(DEFAULT_GEONAMES_PATH).load_settlements()
        stations = DbStationCsvProvider(DEFAULT_DB_STATIONS_PATH).load_stations()
        cls.estimator = TravelTimeEstimator(settlements, stations)
        cls.settlement_count = len(settlements)
        cls.station_count = len(stations)

    def test_loaded_full_german_dataset(self) -> None:
        self.assertGreater(self.settlement_count, 10000)
        self.assertGreater(self.station_count, 5000)

    def test_major_cities_snap_to_long_distance_hubs(self) -> None:
        estimate = self.estimator.estimate_by_name("Berlin", "München")
        self.assertEqual(estimate.origin_station.tier.value, "long_distance")
        self.assertEqual(estimate.destination_station.tier.value, "long_distance")
        # 504 km trunk -> 3 x 20 min distance-based transfer buffer (no feeder transfer).
        self.assertEqual(estimate.legs.transfer_minutes, 60.0)

    def test_reference_routes_within_fifty_percent(self) -> None:
        for origin, destination, expected_minutes in REFERENCE_ROUTES:
            estimate = self.estimator.estimate_by_name(origin, destination)
            low_bound = expected_minutes * 0.50
            high_bound = expected_minutes * 1.50
            self.assertTrue(
                low_bound <= estimate.total_minutes <= high_bound,
                f"{origin} -> {destination}: got {estimate.total_minutes:.1f} min, "
                f"expected ~{expected_minutes:.1f} min ({low_bound:.0f}-{high_bound:.0f})",
            )

    def test_rural_village_woernitz_to_berlin(self) -> None:
        estimate = self.estimator.estimate_by_name("Wörnitz", "Berlin")
        self.assertEqual(estimate.mode, "rail")
        self.assertGreater(estimate.total_minutes, 220.0)
        self.assertLess(estimate.total_minutes, 550.0)


if __name__ == "__main__":
    unittest.main()
