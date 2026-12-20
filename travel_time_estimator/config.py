"""Tunable heuristic configuration for public-transport travel-time estimation."""

from dataclasses import dataclass, field

from travel_time_estimator.models import StationTier


def default_station_wait_minutes() -> dict[StationTier, float]:
    """Return default average wait minutes per station service tier.

    Returns:
        Mapping from StationTier to assumed average wait time in minutes.
    """
    return {
        StationTier.LONG_DISTANCE: 15.0,
        StationTier.REGIONAL: 20.0,
        StationTier.LOCAL: 25.0,
    }


@dataclass(frozen=True)
class EstimationConfig:
    """Parameters governing access, rail, feeder, and bus-fallback estimates.

    Keeping these values in one dataclass makes later calibration against
    real timetables (such as DELFI GTFS) straightforward.
    """

    same_place_threshold_km: float = 0.05
    walk_threshold_km: float = 2.0
    walking_speed_kmh: float = 4.5
    bus_speed_kmh: float = 28.0
    bus_access_wait_minutes: float = 10.0
    direct_bus_max_km: float = 25.0
    direct_bus_wait_minutes: float = 12.0
    road_detour_factor: float = 1.25
    rail_detour_factor: float = 1.22
    long_distance_km: float = 150.0
    medium_distance_km: float = 50.0
    # Snap city-center centroids to a nearby FV hub instead of an adjacent S-Bahn halt.
    fv_hub_snap_km: float = 5.0
    fv_hub_candidates_k: int = 3
    fv_hub_search_km: float = 80.0
    long_direct_rail_kmh: float = 140.0
    long_trunk_rail_kmh: float = 130.0
    medium_direct_rail_kmh: float = 115.0
    medium_regional_rail_kmh: float = 80.0
    short_rail_kmh: float = 55.0
    feeder_rail_kmh: float = 65.0
    feeder_detour_factor: float = 1.35
    feeder_transfer_minutes: float = 18.0
    local_medium_transfer_minutes: float = 10.0
    # Conservative buffer for typical long-distance train switches (0 disables).
    distance_transfer_penalty_minutes: float = 20.0
    distance_transfer_step_km: float = 150.0
    station_wait_minutes: dict[StationTier, float] = field(
        default_factory=default_station_wait_minutes
    )
