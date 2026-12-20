"""Tests for the command-line interface using fixture data."""

import io
from contextlib import redirect_stderr, redirect_stdout
import json
from pathlib import Path
import tempfile
import unittest

from travel_time_estimator.cli import main

SAMPLE_DIR = Path(__file__).parent / "sample_data"


class TestCli(unittest.TestCase):
    """Verifies estimate and stats CLI commands run cleanly."""

    def test_cli_estimate_json_output(self) -> None:
        buffer = io.StringIO()
        args = [
            "estimate",
            "Berlin",
            "München",
            "--geonames",
            str(SAMPLE_DIR / "sample_geonames.txt"),
            "--stations",
            str(SAMPLE_DIR / "sample_db_stations.csv"),
            "--json",
        ]
        with redirect_stdout(buffer):
            exit_code = main(args)
        self.assertEqual(exit_code, 0)
        payload = json.loads(buffer.getvalue())
        self.assertEqual(payload["origin"], "Berlin")
        self.assertEqual(payload["destination"], "München")
        self.assertEqual(payload["mode"], "rail")
        self.assertGreater(payload["total_minutes"], 180.0)

    def test_cli_stats_command(self) -> None:
        buffer = io.StringIO()
        args = [
            "stats",
            "--geonames",
            str(SAMPLE_DIR / "sample_geonames.txt"),
            "--stations",
            str(SAMPLE_DIR / "sample_db_stations.csv"),
        ]
        with redirect_stdout(buffer):
            exit_code = main(args)
        self.assertEqual(exit_code, 0)
        output = buffer.getvalue()
        self.assertIn("Settlements: 10", output)
        self.assertIn("Stations: 7", output)

    def test_cli_prints_reason_for_direct_bus_choice(self) -> None:
        buffer = io.StringIO()
        args = [
            "estimate",
            "Nürnberg",
            "Erlangen",
        ]
        with redirect_stdout(buffer):
            exit_code = main(args)
        self.assertEqual(exit_code, 0)
        output = buffer.getvalue()
        self.assertIn("Reason:", output)
        self.assertIn("rail", output)

    def test_cli_suggests_nurnberg_typo_on_stderr(self) -> None:
        stderr_buffer = io.StringIO()
        with redirect_stderr(stderr_buffer):
            exit_code = main(["estimate", "Nurnberg", "Erlangen"])
        self.assertEqual(exit_code, 2)
        error_text = stderr_buffer.getvalue()
        self.assertIn("Did you mean", error_text)
        self.assertIn("Nürnberg", error_text)

    def test_cli_build_dataset_command(self) -> None:
        buffer = io.StringIO()
        with tempfile.TemporaryDirectory() as tmp_dir:
            args = [
                "build-dataset",
                "--geonames",
                str(SAMPLE_DIR / "sample_geonames.txt"),
                "--stations",
                str(SAMPLE_DIR / "sample_db_stations.csv"),
                "--output-dir",
                tmp_dir,
            ]
            with redirect_stdout(buffer):
                exit_code = main(args)
            self.assertEqual(exit_code, 0)
            self.assertTrue((Path(tmp_dir) / "settlements.csv").exists())
            self.assertTrue((Path(tmp_dir) / "stations.csv").exists())
        self.assertIn("settlements.csv", buffer.getvalue())

    def test_cli_stats_falls_back_to_geonames_stations_when_missing(self) -> None:
        buffer = io.StringIO()
        args = [
            "stats",
            "--geonames",
            str(SAMPLE_DIR / "sample_geonames.txt"),
            "--stations",
            str(SAMPLE_DIR / "nonexistent.csv"),
        ]
        with redirect_stdout(buffer):
            exit_code = main(args)
        self.assertEqual(exit_code, 0)
        self.assertIn("Stations: 2", buffer.getvalue())

    def test_cli_estimate_same_place_and_hours_format(self) -> None:
        same_buf = io.StringIO()
        long_buf = io.StringIO()
        with redirect_stdout(same_buf):
            same_code = main(["estimate", "Berlin", "Berlin"])
        with redirect_stdout(long_buf):
            long_code = main(["estimate", "Berlin", "München"])
        self.assertEqual(same_code, 0)
        self.assertEqual(long_code, 0)
        self.assertIn("Mode: same_place", same_buf.getvalue())
        self.assertIn("6h ", long_buf.getvalue())

    def test_cli_ambiguous_origin_hint_uses_real_destination(self) -> None:
        stderr_buffer = io.StringIO()
        with redirect_stderr(stderr_buffer):
            exit_code = main(["estimate", "Mühlhausen", "Berlin"])
        self.assertEqual(exit_code, 2)
        error_text = stderr_buffer.getvalue()
        self.assertIn('"Mühlhausen" "Berlin" --origin-state BW', error_text)
        self.assertNotIn("<destination>", error_text)

    def test_cli_ambiguous_destination_hint_uses_real_origin(self) -> None:
        stderr_buffer = io.StringIO()
        with redirect_stderr(stderr_buffer):
            exit_code = main(["estimate", "Berlin", "Mühlhausen"])
        self.assertEqual(exit_code, 2)
        error_text = stderr_buffer.getvalue()
        self.assertIn('"Berlin" "Mühlhausen" --destination-state BW', error_text)
        self.assertNotIn("<destination>", error_text)


if __name__ == "__main__":
    unittest.main()
