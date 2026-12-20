"""Tests for geographic distance and nearest-station lookup helpers."""

import unittest

from travel_time_estimator.geo import StationSpatialIndex, haversine_km
from travel_time_estimator.models import Station, StationTier


class TestGeo(unittest.TestCase):
    """Covers haversine calculations and spatial nearest-station search."""

    def test_haversine_zero_distance(self) -> None:
        self.assertAlmostEqual(haversine_km(52.52, 13.40, 52.52, 13.40), 0.0, places=6)

    def test_haversine_berlin_to_munich(self) -> None:
        distance = haversine_km(52.5233, 13.41377, 48.13715, 11.57612)
        self.assertTrue(500.0 <= distance <= 510.0, f"Unexpected distance: {distance}")

    def test_spatial_index_finds_exact_nearest_station(self) -> None:
        stations = [
            Station("1", "Far", 48.14, 11.56, StationTier.LONG_DISTANCE),
            Station("2", "Near", 52.53, 13.37, StationTier.REGIONAL),
            Station("3", "Mid", 50.11, 8.66, StationTier.LOCAL),
        ]
        index = StationSpatialIndex(stations)
        station, distance_km = index.find_nearest(52.5233, 13.41377)
        self.assertEqual(station.station_id, "2")
        self.assertLess(distance_km, 5.0)

    def test_spatial_index_handles_grid_boundary_neighbor(self) -> None:
        stations = [
            Station("west", "West", 50.00, 9.99, StationTier.REGIONAL),
            Station("east", "East", 50.00, 10.15, StationTier.REGIONAL),
        ]
        index = StationSpatialIndex(stations)
        station, _ = index.find_nearest(50.00, 10.01)
        self.assertEqual(station.station_id, "west")

    def test_spatial_index_rejects_empty_station_list(self) -> None:
        with self.assertRaises(ValueError):
            StationSpatialIndex([])

    def test_spatial_index_rejects_non_positive_cell_size(self) -> None:
        station = Station("1", "One", 50.0, 10.0, StationTier.REGIONAL)
        with self.assertRaises(ValueError):
            StationSpatialIndex([station], cell_deg=0.0)

    def test_find_k_nearest_returns_sorted_candidates(self) -> None:
        stations = [
            Station("far", "Far", 50.0, 12.0, StationTier.LONG_DISTANCE),
            Station("near", "Near", 50.0, 10.05, StationTier.LONG_DISTANCE),
            Station("mid", "Mid", 50.0, 10.30, StationTier.LONG_DISTANCE),
        ]
        index = StationSpatialIndex(stations)
        results = index.find_k_nearest(50.0, 10.0, k=2)
        self.assertEqual([item[0].station_id for item in results], ["near", "mid"])
        self.assertLess(results[0][1], results[1][1])

    def test_find_k_nearest_respects_max_distance_km(self) -> None:
        stations = [
            Station("near", "Near", 50.0, 10.05, StationTier.LONG_DISTANCE),
            Station("far", "Far", 52.0, 12.0, StationTier.LONG_DISTANCE),
        ]
        index = StationSpatialIndex(stations)
        results = index.find_k_nearest(50.0, 10.0, k=3, max_distance_km=20.0)
        self.assertEqual([item[0].station_id for item in results], ["near"])

    def test_find_k_nearest_returns_empty_for_zero_k(self) -> None:
        station = Station("1", "One", 50.0, 10.0, StationTier.REGIONAL)
        index = StationSpatialIndex([station])
        self.assertEqual(index.find_k_nearest(50.0, 10.0, k=0), [])


if __name__ == "__main__":
    unittest.main()
