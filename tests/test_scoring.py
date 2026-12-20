"""Tests for pure leg-scoring and selection-reason formatting helpers."""

import unittest

from travel_time_estimator.config import EstimationConfig
from travel_time_estimator.models import LegBreakdown, StationTier
from travel_time_estimator.scoring import (
    access_minutes,
    direct_bus_minutes,
    distance_transfer_penalty_minutes,
    format_bus_won_reason,
    format_rail_breakdown,
    format_rail_won_reason,
    initial_wait_minutes,
    rail_speed_and_transfer,
)


class TestScoring(unittest.TestCase):
    """Covers all speed, wait, transfer, and explanation formatting branches."""

    def setUp(self) -> None:
        self.config = EstimationConfig()

    def test_access_minutes_walks_within_threshold_and_buses_beyond(self) -> None:
        walk = access_minutes(1.0, self.config)
        bus = access_minutes(5.0, self.config)
        self.assertAlmostEqual(walk, (1.25 / 4.5) * 60.0, places=4)
        self.assertAlmostEqual(bus, (6.25 / 28.0) * 60.0 + 10.0, places=4)

    def test_direct_bus_minutes(self) -> None:
        expected = (10.0 * 1.25 / 28.0) * 60.0 + 12.0
        self.assertAlmostEqual(direct_bus_minutes(10.0, self.config), expected, places=4)

    def test_rail_speed_and_transfer_long_medium_and_short(self) -> None:
        long_fv = rail_speed_and_transfer(
            200.0, StationTier.LONG_DISTANCE, StationTier.LONG_DISTANCE, self.config
        )
        long_mixed = rail_speed_and_transfer(
            200.0, StationTier.LONG_DISTANCE, StationTier.REGIONAL, self.config
        )
        long_rural = rail_speed_and_transfer(
            200.0, StationTier.LOCAL, StationTier.REGIONAL, self.config
        )
        med_fv = rail_speed_and_transfer(
            80.0, StationTier.LONG_DISTANCE, StationTier.LONG_DISTANCE, self.config
        )
        med_local = rail_speed_and_transfer(
            80.0, StationTier.LOCAL, StationTier.LOCAL, self.config
        )
        med_mixed = rail_speed_and_transfer(
            80.0, StationTier.REGIONAL, StationTier.LOCAL, self.config
        )
        short = rail_speed_and_transfer(
            20.0, StationTier.LONG_DISTANCE, StationTier.LONG_DISTANCE, self.config
        )
        self.assertEqual(long_fv, (self.config.long_direct_rail_kmh, 0.0))
        self.assertEqual(
            long_mixed,
            (self.config.long_trunk_rail_kmh, self.config.feeder_transfer_minutes),
        )
        self.assertEqual(
            long_rural,
            (self.config.long_trunk_rail_kmh, 2 * self.config.feeder_transfer_minutes),
        )
        self.assertEqual(med_fv, (self.config.medium_direct_rail_kmh, 0.0))
        self.assertEqual(
            med_local,
            (
                self.config.medium_regional_rail_kmh,
                self.config.local_medium_transfer_minutes,
            ),
        )
        self.assertEqual(med_mixed, (self.config.medium_regional_rail_kmh, 0.0))
        self.assertEqual(short, (self.config.short_rail_kmh, 0.0))

    def test_initial_wait_uses_slower_endpoint(self) -> None:
        wait = initial_wait_minutes(
            StationTier.LONG_DISTANCE, StationTier.LOCAL, self.config
        )
        self.assertEqual(wait, self.config.station_wait_minutes[StationTier.LOCAL])

    def test_distance_transfer_penalty_steps_and_disable(self) -> None:
        self.assertEqual(distance_transfer_penalty_minutes(149.9, self.config), 0.0)
        self.assertEqual(distance_transfer_penalty_minutes(150.0, self.config), 20.0)
        self.assertEqual(distance_transfer_penalty_minutes(305.0, self.config), 40.0)
        disabled = EstimationConfig(distance_transfer_penalty_minutes=0.0)
        self.assertEqual(distance_transfer_penalty_minutes(500.0, disabled), 0.0)

    def test_format_breakdown_and_reasons(self) -> None:
        legs_with_transfer = LegBreakdown(10.0, 20.0, 100.0, 18.0, 12.0)
        legs_no_transfer = LegBreakdown(5.0, 15.0, 20.0, 0.0, 5.0)
        self.assertIn("transfer=18.0", format_rail_breakdown(legs_with_transfer))
        self.assertNotIn("transfer=", format_rail_breakdown(legs_no_transfer))
        bus_reason = format_bus_won_reason(40.0, 45.0, legs_no_transfer)
        rail_reason = format_rail_won_reason(30.0, 42.0)
        self.assertIn("5.0 min faster", bus_reason)
        self.assertIn("12.0 min faster", rail_reason)


if __name__ == "__main__":
    unittest.main()
