"""Tests for the default bundled-dataset loader helper."""

import unittest

from travel_time_estimator import EstimationConfig, load_default_estimator


class TestLoader(unittest.TestCase):
    """Covers load_default_estimator with default and custom configs."""

    def test_loads_bundled_dataset_and_estimates_route(self) -> None:
        estimator = load_default_estimator()
        estimate = estimator.estimate_by_name("Berlin", "München")
        self.assertEqual(estimate.mode, "rail")
        self.assertGreater(estimate.total_minutes, 200.0)

    def test_accepts_custom_estimation_config(self) -> None:
        slower = EstimationConfig(long_direct_rail_kmh=100.0)
        default_est = load_default_estimator()
        slower_est = load_default_estimator(config=slower)
        fast_result = default_est.estimate_by_name("Berlin", "München")
        slow_result = slower_est.estimate_by_name("Berlin", "München")
        self.assertGreater(slow_result.total_minutes, fast_result.total_minutes)


if __name__ == "__main__":
    unittest.main()
