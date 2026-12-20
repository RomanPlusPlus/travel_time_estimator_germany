"""Geographic distance calculations and stdlib grid nearest-station index."""

from collections import defaultdict
import math

from travel_time_estimator.constants import (
    DEFAULT_GRID_CELL_DEGREES,
    EARTH_RADIUS_KM,
)
from travel_time_estimator.models import Station


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Compute great-circle distance in kilometers between two WGS84 points.

    Args:
        lat1: First point latitude in decimal degrees.
        lon1: First point longitude in decimal degrees.
        lat2: Second point latitude in decimal degrees.
        lon2: Second point longitude in decimal degrees.

    Returns:
        Straight-line surface distance in kilometers.
    """
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    delta_phi = math.radians(lat2 - lat1)
    delta_lambda = math.radians(lon2 - lon1)
    sine_half_lat = math.sin(delta_phi / 2.0)
    sine_half_lon = math.sin(delta_lambda / 2.0)
    arc = sine_half_lat * sine_half_lat + (
        math.cos(phi1) * math.cos(phi2) * sine_half_lon * sine_half_lon
    )
    central_angle = 2.0 * math.atan2(math.sqrt(arc), math.sqrt(max(0.0, 1.0 - arc)))
    return EARTH_RADIUS_KM * central_angle


def _cell_key(latitude: float, longitude: float, cell_deg: float) -> tuple[int, int]:
    """Map coordinates to an integer spatial grid cell."""
    return (math.floor(latitude / cell_deg), math.floor(longitude / cell_deg))


def _ring_min_possible_km(
    ring: int,
    latitude: float,
    cell_deg: float,
) -> float:
    """Return a safe lower bound in km to cells strictly outside a ring."""
    min_deg_offset = max(0, ring) * cell_deg
    lat_km_per_deg = 110.57
    lon_km_per_deg = max(10.0, 111.32 * math.cos(math.radians(latitude)))
    return min_deg_offset * min(lat_km_per_deg, lon_km_per_deg)


class StationSpatialIndex:
    """Zero-dependency spatial grid index for fast nearest-station queries."""

    def __init__(
        self,
        stations: list[Station],
        cell_deg: float = DEFAULT_GRID_CELL_DEGREES,
    ) -> None:
        """Build a grid index from a non-empty list of stations.

        Args:
            stations: Railway stations to index.
            cell_deg: Grid cell width/height in decimal degrees.

        Raises:
            ValueError: If stations is empty or cell_deg is not positive.
        """
        if not stations:
            raise ValueError("Cannot build StationSpatialIndex with zero stations.")
        if cell_deg <= 0:
            raise ValueError("cell_deg must be positive.")
        self._stations = list(stations)
        self._cell_deg = cell_deg
        self._cells: dict[tuple[int, int], list[Station]] = defaultdict(list)
        for station in self._stations:
            key = _cell_key(station.latitude, station.longitude, cell_deg)
            self._cells[key].append(station)

    def _collect_ring_candidates(
        self,
        center_row: int,
        center_col: int,
        ring: int,
    ) -> list[Station]:
        """Collect all stations lying on the square ring at Chebyshev distance ring."""
        candidates: list[Station] = []
        for row in range(center_row - ring, center_row + ring + 1):
            for col in range(center_col - ring, center_col + ring + 1):
                on_border7 = (
                    abs(row - center_row) == ring or abs(col - center_col) == ring
                )
                if on_border7:
                    candidates.extend(self._cells.get((row, col), ()))
        return candidates

    def find_nearest(self, latitude: float, longitude: float) -> tuple[Station, float]:
        """Find the closest station to the given coordinates.

        Args:
            latitude: Query latitude in decimal degrees.
            longitude: Query longitude in decimal degrees.

        Returns:
            Tuple of (nearest Station, straight-line distance in kilometers).
        """
        center_row, center_col = _cell_key(latitude, longitude, self._cell_deg)
        best_station: Station | None = None
        best_distance = math.inf
        ring = 0
        while True:
            for station in self._collect_ring_candidates(center_row, center_col, ring):
                distance = haversine_km(
                    latitude, longitude, station.latitude, station.longitude
                )
                if distance < best_distance:
                    best_distance = distance
                    best_station = station
            ring_lower_bound = _ring_min_possible_km(ring, latitude, self._cell_deg)
            if best_station is not None and ring_lower_bound > best_distance:
                break
            ring += 1
        assert best_station is not None
        return best_station, best_distance

    def find_k_nearest(
        self,
        latitude: float,
        longitude: float,
        k: int,
        max_distance_km: float | None = None,
    ) -> list[tuple[Station, float]]:
        """Find up to k closest stations sorted by straight-line distance.

        Args:
            latitude: Query latitude in decimal degrees.
            longitude: Query longitude in decimal degrees.
            k: Maximum number of stations to return.
            max_distance_km: Optional upper distance cutoff in kilometers.

        Returns:
            List of (Station, distance_km) tuples sorted nearest-first.
        """
        if k <= 0:
            return []
        center_row, center_col = _cell_key(latitude, longitude, self._cell_deg)
        best: list[tuple[float, Station]] = []
        target = min(k, len(self._stations))
        ring = 0
        while True:
            for station in self._collect_ring_candidates(center_row, center_col, ring):
                distance = haversine_km(
                    latitude, longitude, station.latitude, station.longitude
                )
                within_cap7 = max_distance_km is None or distance <= max_distance_km
                if within_cap7:
                    best.append((distance, station))
            best.sort(key=lambda item: item[0])
            if len(best) > target:
                best = best[:target]
            ring_lower_bound = _ring_min_possible_km(ring, latitude, self._cell_deg)
            enough_found7 = len(best) >= target and ring_lower_bound > best[-1][0]
            exceeded_cap7 = (
                max_distance_km is not None and ring_lower_bound > max_distance_km
            )
            if enough_found7 or exceeded_cap7:
                break
            ring += 1
        return [(station, distance) for distance, station in best]
