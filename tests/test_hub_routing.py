"""Tests for explicit FV-hub and feeder heuristic routing (STAGE_5)."""

import unittest

from travel_time_estimator.config import EstimationConfig
from travel_time_estimator.estimator import TravelTimeEstimator
from travel_time_estimator.models import Settlement, Station, StationTier


class TestHubFeederRouting(unittest.TestCase):
    """Covers multi-leg FV hub selection, feeder vs direct bus, and fallbacks."""

    def test_long_trip_to_village_uses_explicit_fv_hub_and_feeder_steps(self) -> None:
        origin = Settlement("orig", "City", "City", 52.52, 13.40, "BE", "1", 1_000_000)
        dest = Settlement("dest", "Village", "Village", 48.30, 11.10, "BY", "2", 500)
        stations = [
            Station("fv1", "City Hbf", 52.52, 13.40, StationTier.LONG_DISTANCE),
            Station("fv2", "Hub Hbf", 48.14, 11.56, StationTier.LONG_DISTANCE),
            Station("loc", "Village Halt", 48.30, 11.11, StationTier.LOCAL),
        ]
        estimate = TravelTimeEstimator([origin, dest], stations).estimate(origin, dest)
        step_kinds = [step.kind for step in estimate.route_steps]
        self.assertEqual(estimate.mode, "rail")
        self.assertIn("trunk_rail", step_kinds)
        self.assertIn("transfer", step_kinds)
        self.assertIn("regional_rail", step_kinds)
        self.assertEqual(estimate.destination_station.station_id, "loc")
        self.assertEqual(estimate.legs.wait_minutes, 15.0)
        self.assertGreater(estimate.legs.transfer_minutes, 0.0)
        payload = estimate.to_dict()
        self.assertIn("route_steps", payload)
        self.assertEqual(len(payload["route_steps"]), len(estimate.route_steps))

    def test_direct_bus_from_fv_hub_beats_slow_feeder_when_close(self) -> None:
        origin = Settlement("orig", "City", "City", 52.52, 13.40, "BE", "1", 1_000_000)
        dest = Settlement("dest", "Suburb", "Suburb", 48.14, 11.40, "BY", "2", 5000)
        stations = [
            Station("fv1", "City Hbf", 52.52, 13.40, StationTier.LONG_DISTANCE),
            Station("fv2", "Hub Hbf", 48.14, 11.56, StationTier.LONG_DISTANCE),
            Station("loc", "Suburb Halt", 48.14, 11.41, StationTier.LOCAL),
        ]
        estimate = TravelTimeEstimator([origin, dest], stations).estimate(origin, dest)
        step_kinds = [step.kind for step in estimate.route_steps]
        self.assertEqual(estimate.destination_station.station_id, "fv2")
        self.assertNotIn("regional_rail", step_kinds)
        self.assertEqual(estimate.legs.transfer_minutes, 60.0)
        self.assertIn("bus", step_kinds)

    def test_avoids_backtracking_past_destination_using_k_nearest_fv_hubs(self) -> None:
        origin = Settlement("orig", "North", "North", 53.0, 10.0, "HH", "1", 500_000)
        dest = Settlement("dest", "Village", "Village", 49.0, 10.0, "BY", "2", 1000)
        stations = [
            Station("fv_orig", "North Hbf", 53.0, 10.0, StationTier.LONG_DISTANCE),
            # Closer to dest, but past dest relative to North.
            Station("fv_past", "South Hub", 48.80, 10.0, StationTier.LONG_DISTANCE),
            # Slightly farther from dest, but directly on the way from North.
            Station("fv_before", "Mid Hub", 49.25, 10.0, StationTier.LONG_DISTANCE),
            Station("reg_dest", "Village Bf", 49.0, 10.01, StationTier.REGIONAL),
        ]
        estimate = TravelTimeEstimator([origin, dest], stations).estimate(origin, dest)
        trunk_steps = [s for s in estimate.route_steps if s.kind == "trunk_rail"]
        self.assertEqual(len(trunk_steps), 1)
        self.assertEqual(trunk_steps[0].to_name, "Mid Hub")

    def test_major_city_to_major_city_has_no_feeder_or_transfer(self) -> None:
        origin = Settlement("a", "A", "A", 52.52, 13.40, "BE", "1", 1_000_000)
        dest = Settlement("b", "B", "B", 48.14, 11.58, "BY", "2", 1_000_000)
        stations = [
            Station("fv1", "A Hbf", 52.52, 13.40, StationTier.LONG_DISTANCE),
            Station("fv2", "B Hbf", 48.14, 11.58, StationTier.LONG_DISTANCE),
            Station("sb1", "A S-Bahn", 52.5205, 13.4005, StationTier.REGIONAL),
        ]
        estimate = TravelTimeEstimator([origin, dest], stations).estimate(origin, dest)
        self.assertEqual(estimate.legs.transfer_minutes, 60.0)
        self.assertEqual(estimate.origin_station.station_id, "fv1")
        self.assertEqual(estimate.destination_station.station_id, "fv2")
        step_kinds = [step.kind for step in estimate.route_steps]
        self.assertNotIn("regional_rail", step_kinds)
        self.assertEqual(step_kinds.count("transfer"), 1)

    def test_village_to_village_long_distance_has_two_transfers(self) -> None:
        origin = Settlement("a", "V1", "V1", 53.0, 10.5, "NI", "1", 500)
        dest = Settlement("b", "V2", "V2", 48.0, 10.5, "BY", "2", 500)
        stations = [
            Station("loc1", "V1 Halt", 53.0, 10.505, StationTier.LOCAL),
            Station("fv1", "Hub North", 52.5, 10.5, StationTier.LONG_DISTANCE),
            Station("fv2", "Hub South", 48.5, 10.5, StationTier.LONG_DISTANCE),
            Station("loc2", "V2 Halt", 48.0, 10.505, StationTier.LOCAL),
        ]
        estimate = TravelTimeEstimator([origin, dest], stations).estimate(origin, dest)
        transfer_steps = [s for s in estimate.route_steps if s.kind == "transfer"]
        feeder_steps = [s for s in estimate.route_steps if s.kind == "regional_rail"]
        self.assertEqual(len(feeder_steps), 2)
        self.assertEqual(len(transfer_steps), 3)
        # 2 feeder transfers (18 min each) + 2 x 20 min distance transfer steps (~445 km).
        self.assertEqual(
            estimate.legs.transfer_minutes,
            2 * EstimationConfig().feeder_transfer_minutes + 40.0,
        )

    def test_medium_direct_regional_beats_out_of_the_way_fv_hub(self) -> None:
        origin = Settlement("a", "TownA", "TownA", 50.0, 10.0, "BY", "1", 10_000)
        dest = Settlement("b", "TownB", "TownB", 50.0, 10.85, "BY", "2", 10_000)
        stations = [
            Station("reg1", "TownA Bf", 50.0, 10.0, StationTier.REGIONAL),
            Station("reg2", "TownB Bf", 50.0, 10.85, StationTier.REGIONAL),
            # Far north FV hubs requiring big detour + transfers.
            Station("fv1", "Detour North A", 50.45, 10.0, StationTier.LONG_DISTANCE),
            Station("fv2", "Detour North B", 50.45, 10.85, StationTier.LONG_DISTANCE),
        ]
        estimate = TravelTimeEstimator([origin, dest], stations).estimate(origin, dest)
        self.assertEqual(estimate.legs.transfer_minutes, 0.0)
        self.assertEqual(estimate.origin_station.station_id, "reg1")
        self.assertEqual(estimate.destination_station.station_id, "reg2")


if __name__ == "__main__":
    unittest.main()
