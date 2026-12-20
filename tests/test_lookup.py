"""Tests for settlement name lookup and disambiguation."""

from pathlib import Path
import unittest

from travel_time_estimator.lookup import (
    AmbiguousSettlementError,
    SettlementIndex,
    SettlementNotFoundError,
)
from travel_time_estimator.models import Settlement
from travel_time_estimator.providers.geonames import GeoNamesSettlementProvider

SAMPLE_GEONAMES = Path(__file__).parent / "sample_data" / "sample_geonames.txt"


class TestSettlementLookup(unittest.TestCase):
    """Covers exact match, alternate names, suffixes, and duplicates."""

    def setUp(self) -> None:
        settlements = GeoNamesSettlementProvider(SAMPLE_GEONAMES).load_settlements()
        self.index = SettlementIndex(settlements)

    def test_resolves_short_name_and_english_alias(self) -> None:
        by_german = self.index.resolve("München")
        by_alias = self.index.resolve("Munich")
        by_ascii = self.index.resolve("muenchen")
        self.assertEqual(by_german.settlement_id, "6559171")
        self.assertEqual(by_alias.settlement_id, "6559171")
        self.assertEqual(by_ascii.settlement_id, "6559171")

    def test_resolves_ambiguous_name_when_state_is_given(self) -> None:
        with self.assertRaises(AmbiguousSettlementError) as context:
            self.index.resolve("Neustadt")
        self.assertEqual(len(context.exception.candidates), 2)
        bavaria = self.index.resolve("Neustadt", state="BY")
        lower_saxony = self.index.resolve("Neustadt", state="NI")
        self.assertEqual(bavaria.settlement_id, "9000001")
        self.assertEqual(lower_saxony.settlement_id, "9000002")

    def test_raises_for_unknown_settlement(self) -> None:
        with self.assertRaises(SettlementNotFoundError) as context:
            self.index.resolve("Atlantis")
        self.assertIn("Atlantis", str(context.exception))

    def test_suggests_umlaut_dropped_name(self) -> None:
        suggestions = self.index.suggest("Munchen")
        self.assertTrue(suggestions)
        self.assertEqual(suggestions[0].settlement_id, "6559171")
        with self.assertRaises(SettlementNotFoundError) as context:
            self.index.resolve("Munchen")
        message = str(context.exception)
        self.assertIn("Did you mean", message)
        self.assertIn("München", message)
        self.assertEqual(context.exception.suggestions[0].settlement_id, "6559171")

    def test_suggests_minor_typo(self) -> None:
        suggestions = self.index.suggest("Berln")
        self.assertTrue(suggestions)
        self.assertEqual(suggestions[0].display_name, "Berlin")

    def test_suggest_respects_state_filter_and_limit(self) -> None:
        suggestions = self.index.suggest("Neustad", state="BY", limit=1)
        self.assertEqual(len(suggestions), 1)
        self.assertEqual(suggestions[0].state_code, "BY")

    def test_search_returns_candidates_sorted_by_population(self) -> None:
        results = self.index.search("Neustadt")
        self.assertEqual(results[0].settlement_id, "9000002")
        self.assertEqual(results[1].settlement_id, "9000001")

    def test_ambiguous_error_lists_usable_strings_one_per_line(self) -> None:
        settlements = [
            Settlement("1", "Mühlhausen", "Mühlhausen", 49.2, 8.7, "BW", "1", 8753),
            Settlement(
                "2", "Mühlhausen, Markt", "Mühlhausen", 49.7, 10.7, "BY", "2", 1845
            ),
        ]
        index = SettlementIndex(settlements)
        with self.assertRaises(AmbiguousSettlementError) as context:
            index.resolve("Mühlhausen")
        lines = str(context.exception).splitlines()
        self.assertGreaterEqual(len(lines), 3)
        self.assertIn('"Mühlhausen"', lines[1])
        self.assertIn("state: BW", lines[1])
        self.assertIn('"Mühlhausen, Markt"', lines[2])
        self.assertIn("state: BY", lines[2])
        self.assertIn('estimate "Mühlhausen"', lines[-2])
        self.assertIn("--origin-state BW", lines[-2])
        self.assertIn("--destination-state BW", lines[-2])
        self.assertIn('origin_state="BW"', lines[-1])


if __name__ == "__main__":
    unittest.main()
