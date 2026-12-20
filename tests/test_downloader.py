"""Offline tests for dataset download helpers using local file:// URLs."""

from pathlib import Path
import tempfile
import unittest
import zipfile

from travel_time_estimator.providers.downloader import (
    download_db_stations,
    download_geonames,
)


class TestDownloader(unittest.TestCase):
    """Verifies download extraction and saving without hitting the network."""

    def test_download_geonames_fetches_and_extracts_de_txt(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            source_zip = root / "source_DE.zip"
            with zipfile.ZipFile(source_zip, "w") as archive:
                archive.writestr("DE.txt", "sample geonames content\n")
            out_dir = root / "downloads"
            extracted = download_geonames(data_dir=out_dir, url=source_zip.as_uri())
            self.assertEqual(extracted, out_dir / "DE.txt")
            self.assertEqual(
                extracted.read_text(encoding="utf-8"), "sample geonames content\n"
            )

    def test_download_db_stations_saves_csv(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            source_csv = root / "source_stations.csv"
            source_csv.write_text("EVA_NR;NAME\n8011160;Berlin Hbf\n", encoding="utf-8")
            out_dir = root / "downloads"
            saved = download_db_stations(data_dir=out_dir, url=source_csv.as_uri())
            self.assertEqual(saved, out_dir / "db_haltestellen.csv")
            self.assertIn("Berlin Hbf", saved.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
