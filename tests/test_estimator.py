"""Tests for the public-transport travel-time estimator."""

from pathlib import Path
import unittest

from travel_time_estimator.config import EstimationConfig
from travel_time_estimator.estimator import TravelTimeEstimator
from travel_time_estimator.models import Settlement, Station, StationTier
from travel_time_estimator.providers.db_stations import DbStationCsvProvider
from travel_time_estimator.providers.geonames import GeoNamesSettlementProvider

SAMPLE_DIR = Path(__file__).parent / "sample_data"


class TestTravelTimeEstimator(unittest.TestCase):
    """Covers long-distance, rural feeder, short bus hop, and edge cases."""

    def setUp(self) -> None:
        settlements = GeoNamesSettlementProvider(
            SAMPLE_DIR / "sample_geonames.txt"
        ).load_settlements()
        stations = DbStationCsvProvider(
            SAMPLE_DIR / "sample_db_stations.csv"
        ).load_stations()
        self.estimator = TravelTimeEstimator(settlements, stations)

    def test_same_settlement_returns_zero_minutes(self) -> None:
        estimate = self.estimator.estimate_by_name("Berlin", "Berlin")
        self.assertEqual(estimate.mode, "same_place")
        self.assertEqual(estimate.total_minutes, 0.0)
        self.assertEqual(estimate.direct_distance_km, 0.0)
        payload = estimate.to_dict()
        self.assertIsNone(payload["origin_station"])
        self.assertIsNone(payload["alternative_mode"])

    def test_berlin_to_munich_is_realistic_long_distance(self) -> None:
        estimate = self.estimator.estimate_by_name("Berlin", "München")
        self.assertEqual(estimate.mode, "rail")
        self.assertEqual(estimate.origin_station.name, "Berlin Hbf")
        self.assertEqual(estimate.destination_station.name, "München Hbf")
        self.assertTrue(210.0 <= estimate.total_minutes <= 390.0, estimate)

    def test_berlin_to_hamburg_faster_than_berlin_to_munich(self) -> None:
        to_hamburg = self.estimator.estimate_by_name("Berlin", "Hamburg")
        to_munich = self.estimator.estimate_by_name("Berlin", "München")
        self.assertLess(to_hamburg.total_minutes, to_munich.total_minutes)

    def test_nearby_villages_use_direct_bus_instead_of_rail_detour(self) -> None:
        estimate = self.estimator.estimate_by_name("Bergdorf", "Taldorf")
        self.assertEqual(estimate.mode, "direct_bus")
        self.assertLess(estimate.total_minutes, 45.0)
        self.assertEqual(estimate.alternative_mode, "rail")
        self.assertIsNotNone(estimate.alternative_minutes)
        self.assertGreater(estimate.alternative_minutes, estimate.total_minutes)
        self.assertIn("direct_bus", estimate.selection_reason)
        self.assertIn("rail", estimate.selection_reason)

    def test_short_hop_picks_rail_when_faster_than_direct_bus(self) -> None:
        origin = Settlement("a", "A", "A", 50.00, 10.00, "BY", "1", 1000)
        dest = Settlement("b", "B", "B", 50.00, 10.20, "BY", "2", 1000)
        stations = [
            Station("s1", "A Hbf", 50.00, 10.00, StationTier.LONG_DISTANCE),
            Station("s2", "B Hbf", 50.00, 10.20, StationTier.LONG_DISTANCE),
        ]
        fast_config = EstimationConfig(
            short_rail_kmh=120.0,
            direct_bus_wait_minutes=20.0,
        )
        estimate = TravelTimeEstimator(
            [origin, dest], stations, config=fast_config
        ).estimate(origin, dest)
        self.assertEqual(estimate.mode, "rail")
        self.assertEqual(estimate.alternative_mode, "direct_bus")
        self.assertIn("rail", estimate.selection_reason)
        self.assertIn("faster", estimate.selection_reason)

    def test_shared_nearest_station_has_zero_rail_leg(self) -> None:
        origin = Settlement("a", "A", "A", 50.00, 10.00, "BY", "1", 1000)
        dest = Settlement("b", "B", "B", 50.00, 10.01, "BY", "2", 1000)
        only_station = [Station("s1", "Shared", 50.00, 10.005, StationTier.REGIONAL)]
        no_bus_config = EstimationConfig(direct_bus_max_km=0.0)
        estimate = TravelTimeEstimator(
            [origin, dest], only_station, config=no_bus_config
        ).estimate(origin, dest)
        self.assertEqual(estimate.mode, "rail")
        self.assertEqual(estimate.rail_distance_km, 0.0)
        self.assertEqual(estimate.legs.wait_minutes, 0.0)
        self.assertIn("same nearest station", estimate.selection_reason)

    def test_long_distance_estimate_explains_rail_selection(self) -> None:
        estimate = self.estimator.estimate_by_name("Berlin", "München")
        self.assertIn("rail", estimate.selection_reason)
        self.assertIn("direct-bus", estimate.selection_reason)

    def test_rural_village_to_major_city_includes_access_and_feeder_penalty(self) -> None:
        estimate = self.estimator.estimate_by_name("Bergdorf", "Berlin")
        self.assertEqual(estimate.mode, "rail")
        self.assertGreater(estimate.origin_access_km, 2.0)
        self.assertGreater(estimate.legs.transfer_minutes, 0.0)
        self.assertGreater(estimate.total_minutes, 200.0)

    def test_works_without_long_distance_stations(self) -> None:
        origin = Settlement("a", "A", "A", 50.0, 10.0, "BY", "1", 1000)
        dest = Settlement("b", "B", "B", 51.0, 11.0, "TH", "2", 1000)
        stations = [
            Station("s1", "Reg1", 50.0, 10.0, StationTier.REGIONAL),
            Station("s2", "Reg2", 51.0, 11.0, StationTier.REGIONAL),
        ]
        estimate = TravelTimeEstimator([origin, dest], stations).estimate(origin, dest)
        self.assertEqual(estimate.mode, "rail")
        self.assertEqual(estimate.origin_station.tier, StationTier.REGIONAL)


if __name__ == "__main__":
    unittest.main()
