"""Tests for cleaned dataset export, round-trip loading, and defaults."""

from pathlib import Path
import tempfile
import unittest

from travel_time_estimator.constants import (
    DEFAULT_BUNDLED_SETTLEMENTS_PATH,
    DEFAULT_BUNDLED_STATIONS_PATH,
)
from travel_time_estimator.estimator import TravelTimeEstimator
from travel_time_estimator.providers.cleaned import (
    CleanedSettlementProvider,
    CleanedStationProvider,
    export_cleaned_dataset,
)
from travel_time_estimator.providers.db_stations import DbStationCsvProvider
from travel_time_estimator.providers.geonames import GeoNamesSettlementProvider

SAMPLE_DIR = Path(__file__).parent / "sample_data"


class TestCleanedDataset(unittest.TestCase):
    """Verifies exporting compact CSVs and round-tripping all estimator data."""

    def test_export_and_reload_matches_sample_estimates(self) -> None:
        raw_settlements = GeoNamesSettlementProvider(
            SAMPLE_DIR / "sample_geonames.txt"
        ).load_settlements()
        raw_stations = DbStationCsvProvider(
            SAMPLE_DIR / "sample_db_stations.csv"
        ).load_stations()
        with tempfile.TemporaryDirectory() as tmp_dir:
            settlements_path, stations_path = export_cleaned_dataset(
                geonames_path=SAMPLE_DIR / "sample_geonames.txt",
                stations_path=SAMPLE_DIR / "sample_db_stations.csv",
                output_dir=tmp_dir,
            )
            loaded_settlements = CleanedSettlementProvider(
                settlements_path
            ).load_settlements()
            loaded_stations = CleanedStationProvider(stations_path).load_stations()

        self.assertEqual(len(loaded_settlements), len(raw_settlements))
        self.assertEqual(len(loaded_stations), len(raw_stations))

        raw_est = TravelTimeEstimator(raw_settlements, raw_stations)
        clean_est = TravelTimeEstimator(loaded_settlements, loaded_stations)
        for origin, dest in (("Berlin", "Munich"), ("Bergdorf", "Berlin")):
            expected = raw_est.estimate_by_name(origin, dest)
            actual = clean_est.estimate_by_name(origin, dest)
            self.assertEqual(actual.mode, expected.mode)
            self.assertAlmostEqual(actual.total_minutes, expected.total_minutes, places=1)
            self.assertEqual(actual.origin_station.name, expected.origin_station.name)

    def test_export_filters_non_latin_and_redundant_aliases(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            geonames_path = Path(tmp_dir) / "mini.txt"
            geonames_path.write_text(
                "6559171\tMünchen, Landeshauptstadt\tMuenchen\t"
                "09162000,München,Muenchen,Munich,ミュンヘン,Μόναχο\t"
                "48.13715\t11.57612\tA\tADM4\tDE\t\t02\t\t\t09162000\t"
                "1505005\t\t519\tEurope/Berlin\t2025-01-01\n",
                encoding="utf-8",
            )
            settlements_path, _ = export_cleaned_dataset(
                geonames_path=geonames_path,
                stations_path=SAMPLE_DIR / "sample_db_stations.csv",
                output_dir=Path(tmp_dir) / "out",
            )
            loaded = CleanedSettlementProvider(settlements_path).load_settlements()
        self.assertEqual(len(loaded), 1)
        aliases = loaded[0].alternate_names
        self.assertIn("Munich", aliases)
        self.assertNotIn("ミュンヘン", aliases)
        self.assertNotIn("Μόναχο", aliases)
        self.assertNotIn("München", aliases)

    def test_export_is_deterministic_and_sorted(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            first_dir = Path(tmp_dir) / "run1"
            second_dir = Path(tmp_dir) / "run2"
            s1, st1 = export_cleaned_dataset(
                SAMPLE_DIR / "sample_geonames.txt",
                SAMPLE_DIR / "sample_db_stations.csv",
                first_dir,
            )
            s2, st2 = export_cleaned_dataset(
                SAMPLE_DIR / "sample_geonames.txt",
                SAMPLE_DIR / "sample_db_stations.csv",
                second_dir,
            )
            self.assertEqual(s1.read_text(encoding="utf-8"), s2.read_text(encoding="utf-8"))
            self.assertEqual(st1.read_text(encoding="utf-8"), st2.read_text(encoding="utf-8"))

    def test_export_falls_back_to_geonames_stations_when_csv_missing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            missing_stations = Path(tmp_dir) / "does_not_exist.csv"
            _, stations_path = export_cleaned_dataset(
                geonames_path=SAMPLE_DIR / "sample_geonames.txt",
                stations_path=missing_stations,
                output_dir=Path(tmp_dir) / "out",
            )
            loaded = CleanedStationProvider(stations_path).load_stations()
        self.assertEqual(len(loaded), 2)
        self.assertIn("Bahnhof Bergthal", [station.name for station in loaded])

    def test_export_preserves_numeric_category_and_drops_long_aliases(self) -> None:
        long_alias = "A" * 65
        with tempfile.TemporaryDirectory() as tmp_dir:
            geonames_path = Path(tmp_dir) / "mini.txt"
            stations_path = Path(tmp_dir) / "cats.csv"
            geonames_path.write_text(
                f"1\tTestort\tTestort\t{long_alias},12345,AliasName\t"
                "50.0\t10.0\tA\tADM4\tDE\t\t02\t\t\t09000001\t500\n",
                encoding="utf-8",
            )
            stations_path.write_text(
                "EVA_NR;NAME;VERKEHR;LAENGE;BREITE;KATEGORIE\n"
                "10;CatHub;;10.0;50.0;2\n",
                encoding="utf-8",
            )
            out_s, out_st = export_cleaned_dataset(
                geonames_path=geonames_path,
                stations_path=stations_path,
                output_dir=Path(tmp_dir) / "out",
            )
            settlements = CleanedSettlementProvider(out_s).load_settlements()
            stations = CleanedStationProvider(out_st).load_stations()
        self.assertEqual(settlements[0].alternate_names, ("AliasName",))
        self.assertEqual(stations[0].category, 2)

    def test_bundled_dataset_loads_out_of_the_box(self) -> None:
        self.assertTrue(DEFAULT_BUNDLED_SETTLEMENTS_PATH.exists())
        self.assertTrue(DEFAULT_BUNDLED_STATIONS_PATH.exists())
        settlements = CleanedSettlementProvider(
            DEFAULT_BUNDLED_SETTLEMENTS_PATH
        ).load_settlements()
        stations = CleanedStationProvider(DEFAULT_BUNDLED_STATIONS_PATH).load_stations()
        self.assertGreater(len(settlements), 10000)
        self.assertGreater(len(stations), 5000)
        estimator = TravelTimeEstimator(settlements, stations)
        estimate = estimator.estimate_by_name("Berlin", "Munich")
        self.assertEqual(estimate.mode, "rail")
        self.assertEqual(estimate.origin_station.tier.value, "long_distance")


if __name__ == "__main__":
    unittest.main()
