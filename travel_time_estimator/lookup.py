"""Settlement name normalization, search, disambiguation, and suggestions."""

from collections import defaultdict
import difflib
import unicodedata

from travel_time_estimator.models import Settlement


def _format_candidate(item: Settlement) -> str:
    """Format a settlement briefly for error and suggestion messages."""
    return f"{item.display_name} ({item.state_code}, pop {item.population})"


def _format_ambiguous_option(item: Settlement) -> str:
    """Format one ambiguous match with the exact name string and state to use."""
    usable_name = item.name if item.name else item.display_name
    return f'  - "{usable_name}" (state: {item.state_code}, pop {item.population})'


class SettlementNotFoundError(LookupError):
    """Raised when no municipality matches the requested query."""

    def __init__(
        self, query: str, suggestions: tuple[Settlement, ...] = ()
    ) -> None:
        """Store query details and optional close-match suggestions.

        Args:
            query: Original user-provided settlement name.
            suggestions: Suggested Settlement matches ordered by relevance.
        """
        self.query = query
        self.suggestions = suggestions
        message = f"Settlement not found: '{query}'."
        if suggestions:
            formatted = ", ".join(_format_candidate(item) for item in suggestions)
            message = f"{message} Did you mean: {formatted}?"
        super().__init__(message)


class AmbiguousSettlementError(LookupError):
    """Raised when multiple municipalities share the same name without state."""

    def __init__(self, query: str, candidates: list[Settlement]) -> None:
        """Store query details and matching candidate municipalities.

        Args:
            query: Original user-provided settlement name.
            candidates: Matching settlements sorted by population descending.
        """
        self.query = query
        self.candidates = candidates
        lines = [
            f"Ambiguous settlement '{query}'. Matches (specify exact name or state):"
        ]
        for item in candidates[:5]:
            lines.append(_format_ambiguous_option(item))
        remaining = len(candidates) - 5
        if remaining > 0:
            lines.append(f"  ... and {remaining} more matches.")
        sample_name = (
            candidates[0].name if candidates[0].name else candidates[0].display_name
        )
        sample_state = candidates[0].state_code
        lines.append(
            f'Example CLI: python3 -m travel_time_estimator.cli estimate '
            f'"{sample_name}" "<destination>" --origin-state {sample_state} '
            f'(or --destination-state {sample_state} if it is the destination).'
        )
        lines.append(
            f'Example Python: estimator.estimate_by_name("{sample_name}", '
            f'"<destination>", origin_state="{sample_state}")'
        )
        super().__init__("\n".join(lines))


def _fold_text(name: str, umlaut_map: tuple[tuple[str, str], ...]) -> str:
    """Lowercase, apply umlaut replacements, strip accents, and collapse spaces."""
    lowered = name.strip().lower()
    for source, target in umlaut_map:
        lowered = lowered.replace(source, target)
    decomposed = unicodedata.normalize("NFKD", lowered)
    without_marks = "".join(
        char for char in decomposed if not unicodedata.combining(char)
    )
    return " ".join(without_marks.split())


def normalize_name(name: str) -> str:
    """Fold case, transliterate German umlauts (ü->ue), and strip accents.

    Args:
        name: Raw settlement name or alias.

    Returns:
        Normalized lookup key suitable for dictionary matching.
    """
    return _fold_text(name, (("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("ß", "ss")))


def fold_umlauts_plain(name: str) -> str:
    """Fold umlauts to single ASCII letters (ü->u) for typo-friendly matching.

    Args:
        name: Raw settlement name or alias.

    Returns:
        Plain ASCII-folded key matching users who omit umlauts.
    """
    return _fold_text(name, (("ä", "a"), ("ö", "o"), ("ü", "u"), ("ß", "ss")))


def _dedupe_by_id_sorted(candidates: list[Settlement]) -> list[Settlement]:
    """Deduplicate settlements by ID and sort largest population first."""
    by_id = {item.settlement_id: item for item in candidates}
    return sorted(by_id.values(), key=lambda item: item.population, reverse=True)


class SettlementIndex:
    """Indexes German municipalities by display name, official name, and aliases."""

    def __init__(self, settlements: list[Settlement]) -> None:
        """Build exact, alias, and plain-folded lookup tables from settlements.

        Args:
            settlements: List of municipalities to index.
        """
        self._settlements = list(settlements)
        self._primary_index: dict[str, list[Settlement]] = defaultdict(list)
        self._alias_index: dict[str, list[Settlement]] = defaultdict(list)
        self._plain_index: dict[str, list[Settlement]] = defaultdict(list)
        for item in self._settlements:
            self._index_settlement(item)

    def _index_settlement(self, item: Settlement) -> None:
        """Insert a settlement under primary, alias, and umlaut-dropped keys."""
        primary_keys = {normalize_name(item.display_name), normalize_name(item.name)}
        for key in primary_keys:
            self._primary_index[key].append(item)
        self._plain_index[fold_umlauts_plain(item.display_name)].append(item)
        for alias in item.alternate_names:
            self._alias_index[normalize_name(alias)].append(item)
            self._plain_index[fold_umlauts_plain(alias)].append(item)

    def _filter_by_state(
        self, candidates: list[Settlement], state: str | None
    ) -> list[Settlement]:
        """Filter candidates by two-letter state code when provided."""
        if not state:
            return candidates
        target = state.strip().upper()
        return [item for item in candidates if item.state_code.upper() == target]

    def search(self, query: str, state: str | None = None) -> list[Settlement]:
        """Return all exact/alias matches for a settlement name.

        Args:
            query: Settlement name or alias.
            state: Optional two-letter German state code (e.g. 'BY', 'BE').

        Returns:
            Matching settlements sorted by population descending.
        """
        key = normalize_name(query)
        primary_matches = self._primary_index.get(key, [])
        matches = primary_matches if primary_matches else self._alias_index.get(key, [])
        filtered = self._filter_by_state(matches, state)
        return _dedupe_by_id_sorted(filtered)

    def _collect_fuzzy_matches(
        self, plain_key: str, state: str | None, limit: int, cutoff: float
    ) -> list[Settlement]:
        """Return fuzzy settlement matches against plain-folded keys."""
        close_keys = difflib.get_close_matches(
            plain_key, self._plain_index.keys(), n=limit * 3, cutoff=cutoff
        )
        found: list[Settlement] = []
        for match_key in close_keys:
            found.extend(self._filter_by_state(self._plain_index[match_key], state))
        return found

    def suggest(
        self,
        query: str,
        state: str | None = None,
        limit: int = 5,
        cutoff: float = 0.65,
    ) -> list[Settlement]:
        """Suggest close municipalities for dropped umlauts or minor typos.

        Args:
            query: Unmatched settlement name typed by the user.
            state: Optional two-letter state filter.
            limit: Maximum number of suggestions to return.
            cutoff: Minimum difflib similarity ratio (0.0-1.0).

        Returns:
            Ordered list of unique Settlement suggestions.
        """
        plain_key = fold_umlauts_plain(query)
        exact_plain = _dedupe_by_id_sorted(
            self._filter_by_state(self._plain_index.get(plain_key, []), state)
        )
        ordered: list[Settlement] = []
        seen_ids: set[str] = set()
        for item in exact_plain + self._collect_fuzzy_matches(
            plain_key, state, limit, cutoff
        ):
            if item.settlement_id not in seen_ids:
                seen_ids.add(item.settlement_id)
                ordered.append(item)
            if len(ordered) >= limit:
                break
        return ordered

    def resolve(self, query: str, state: str | None = None) -> Settlement:
        """Resolve a settlement query to exactly one municipality.

        Args:
            query: Settlement name or alias.
            state: Optional two-letter German state code for disambiguation.

        Returns:
            The uniquely matching Settlement.

        Raises:
            SettlementNotFoundError: If no settlement matches (with suggestions).
            AmbiguousSettlementError: If multiple settlements match.
        """
        candidates = self.search(query, state=state)
        if not candidates:
            suggestions = tuple(self.suggest(query, state=state))
            raise SettlementNotFoundError(query, suggestions=suggestions)
        if len(candidates) > 1:
            raise AmbiguousSettlementError(query, candidates)
        return candidates[0]
