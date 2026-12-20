"""Tests for GeoNames and DB station file providers."""

from pathlib import Path
import tempfile
import unittest

from travel_time_estimator.models import StationTier
from travel_time_estimator.providers.db_stations import DbStationCsvProvider
from travel_time_estimator.providers.geonames import (
    GeoNamesSettlementProvider,
    GeoNamesStationProvider,
)

SAMPLE_DIR = Path(__file__).parent / "sample_data"


class TestProviders(unittest.TestCase):
    """Verifies parsing of sample GeoNames TSV and DB station CSV fixtures."""

    def test_geonames_loads_only_valid_adm4_settlements(self) -> None:
        provider = GeoNamesSettlementProvider(SAMPLE_DIR / "sample_geonames.txt")
        settlements = provider.load_settlements()
        names = [item.display_name for item in settlements]
        self.assertEqual(len(settlements), 10)
        self.assertIn("Berlin", names)
        self.assertIn("München", names)
        self.assertNotIn("NichtGemeinde", names)
        self.assertNotIn("BadCoords", names)

    def test_geonames_preserves_state_and_alternate_names(self) -> None:
        provider = GeoNamesSettlementProvider(SAMPLE_DIR / "sample_geonames.txt")
        settlements = {item.settlement_id: item for item in provider.load_settlements()}
        munich = settlements["6559171"]
        self.assertEqual(munich.state_code, "BY")
        self.assertEqual(munich.ags_code, "09162000")
        self.assertEqual(munich.population, 1505005)
        self.assertIn("munich", [name.lower() for name in munich.alternate_names])

    def test_geonames_skips_short_rows_and_defaults_bad_population(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            path = Path(tmp_dir) / "edge.txt"
            path.write_text(
                "too\tfew\tcolumns\n"
                "1\tTeststadt\tTeststadt\t\t50.0\t10.0\tA\tADM4\tDE\t\t02\t\t\t09000001\tnot_an_int\n"
                "2\tBadStn\tBadStn\t\tbad\t10.0\tS\tRSTN\tDE\t\t02\t\t\t\t0\n",
                encoding="utf-8",
            )
            settlements = GeoNamesSettlementProvider(path).load_settlements()
            stations = GeoNamesStationProvider(path).load_stations()
        self.assertEqual(len(settlements), 1)
        self.assertEqual(settlements[0].population, 0)
        self.assertEqual(stations, [])

    def test_geonames_fallback_loads_rstn_and_rstp(self) -> None:
        provider = GeoNamesStationProvider(SAMPLE_DIR / "sample_geonames.txt")
        stations = provider.load_stations()
        self.assertEqual(len(stations), 2)
        tiers = {station.name: station.tier for station in stations}
        self.assertEqual(tiers["Bahnhof Bergthal"], StationTier.REGIONAL)
        self.assertEqual(tiers["Haltepunkt Kleinbach"], StationTier.LOCAL)

    def test_db_csv_loads_stations_with_comma_decimals_and_tiers(self) -> None:
        provider = DbStationCsvProvider(SAMPLE_DIR / "sample_db_stations.csv")
        stations = provider.load_stations()
        self.assertEqual(len(stations), 7)
        by_id = {station.station_id: station for station in stations}
        self.assertEqual(by_id["8011160"].tier, StationTier.LONG_DISTANCE)
        self.assertAlmostEqual(by_id["8011160"].latitude, 52.525589, places=5)
        self.assertAlmostEqual(by_id["8011160"].longitude, 13.369545, places=5)
        self.assertEqual(by_id["8009001"].tier, StationTier.REGIONAL)
        self.assertEqual(by_id["8009002"].tier, StationTier.LOCAL)
        self.assertNotIn("8009003", by_id)

    def test_db_csv_maps_numeric_categories_and_skips_incomplete_rows(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            path = Path(tmp_dir) / "cats.csv"
            path.write_text(
                "EVA_NR;NAME;VERKEHR;LAENGE;BREITE;KATEGORIE\n"
                "1;Hub;;10.0;50.0;1\n"
                "2;Mid;;10.1;50.1;4\n"
                "3;Halt;;10.2;50.2;7\n"
                "4;Unknown;;10.3;50.3;abc\n"
                "5;NoCoords;;;50.0;2\n"
                ";NoId;;10.0;50.0;2\n",
                encoding="utf-8",
            )
            stations = DbStationCsvProvider(path).load_stations()
        by_id = {station.station_id: station for station in stations}
        self.assertEqual(len(by_id), 4)
        self.assertEqual(by_id["1"].tier, StationTier.LONG_DISTANCE)
        self.assertEqual(by_id["2"].tier, StationTier.REGIONAL)
        self.assertEqual(by_id["3"].tier, StationTier.LOCAL)
        self.assertEqual(by_id["4"].tier, StationTier.REGIONAL)
        self.assertIsNone(by_id["4"].category)


if __name__ == "__main__":
    unittest.main()
