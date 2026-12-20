"""Pure heuristic leg-scoring and explanation formatting helpers."""

from travel_time_estimator.config import EstimationConfig
from travel_time_estimator.models import LegBreakdown, StationTier


def access_minutes(distance_km: float, config: EstimationConfig) -> float:
    """Estimate minutes to reach a station from a settlement center.

    Args:
        distance_km: Straight-line distance from settlement centroid to station.
        config: Heuristic speed and detour parameters.

    Returns:
        Estimated access time in minutes.
    """
    road_km = distance_km * config.road_detour_factor
    if distance_km <= config.walk_threshold_km:
        return (road_km / config.walking_speed_kmh) * 60.0
    ride_minutes = (road_km / config.bus_speed_kmh) * 60.0
    return ride_minutes + config.bus_access_wait_minutes


def direct_bus_minutes(direct_km: float, config: EstimationConfig) -> float:
    """Estimate direct local-bus travel minutes between nearby settlements.

    Args:
        direct_km: Straight-line distance between settlements.
        config: Heuristic speed, detour, and wait parameters.

    Returns:
        Estimated direct-bus time in minutes.
    """
    road_km = direct_km * config.road_detour_factor
    return (road_km / config.bus_speed_kmh) * 60.0 + config.direct_bus_wait_minutes


def rail_speed_and_transfer(
    rail_straight_km: float,
    origin_tier: StationTier,
    destination_tier: StationTier,
    config: EstimationConfig,
) -> tuple[float, float]:
    """Select trunk rail cruise speed (km/h) and feeder transfer penalty (min).

    Args:
        rail_straight_km: Straight-line distance between selected stations.
        origin_tier: Service tier of the origin station.
        destination_tier: Service tier of the destination station.
        config: Heuristic speed and penalty parameters.

    Returns:
        Tuple of (speed_kmh, transfer_penalty_minutes).
    """
    both_fv7 = (
        origin_tier == StationTier.LONG_DISTANCE
        and destination_tier == StationTier.LONG_DISTANCE
    )
    if rail_straight_km >= config.long_distance_km:
        if both_fv7:
            return config.long_direct_rail_kmh, 0.0
        non_fv_count = int(origin_tier != StationTier.LONG_DISTANCE) + int(
            destination_tier != StationTier.LONG_DISTANCE
        )
        return config.long_trunk_rail_kmh, non_fv_count * config.feeder_transfer_minutes
    if rail_straight_km >= config.medium_distance_km:
        if both_fv7:
            return config.medium_direct_rail_kmh, 0.0
        both_local7 = (
            origin_tier == StationTier.LOCAL and destination_tier == StationTier.LOCAL
        )
        penalty = config.local_medium_transfer_minutes if both_local7 else 0.0
        return config.medium_regional_rail_kmh, penalty
    return config.short_rail_kmh, 0.0


def distance_transfer_penalty_minutes(
    rail_straight_km: float, config: EstimationConfig
) -> float:
    """Estimate transfer buffer minutes for long-distance rail switches.

    Adds ``config.distance_transfer_penalty_minutes`` for each full
    ``config.distance_transfer_step_km`` traveled on the trunk rail leg.

    Args:
        rail_straight_km: Straight-line distance of the trunk rail leg in km.
        config: Heuristic configuration containing step km and penalty minutes.

    Returns:
        Distance-based transfer penalty in minutes (0.0 when disabled).
    """
    if (
        config.distance_transfer_step_km <= 0
        or config.distance_transfer_penalty_minutes <= 0
    ):
        return 0.0
    steps = int(rail_straight_km // config.distance_transfer_step_km)
    return steps * config.distance_transfer_penalty_minutes


def initial_wait_minutes(
    origin_tier: StationTier,
    destination_tier: StationTier,
    config: EstimationConfig,
) -> float:
    """Estimate boarding wait time conservatively from the slower endpoint tier.

    Args:
        origin_tier: Service tier of the origin station.
        destination_tier: Service tier of the destination station.
        config: Heuristic wait configuration.

    Returns:
        Assumed initial wait time in minutes.
    """
    return max(
        config.station_wait_minutes[origin_tier],
        config.station_wait_minutes[destination_tier],
    )


def format_rail_breakdown(legs: LegBreakdown) -> str:
    """Format non-zero rail leg minutes for inclusion in selection reasons.

    Args:
        legs: Leg breakdown for a rail estimate.

    Returns:
        Compact human-readable breakdown string.
    """
    parts = [
        f"access_in={legs.origin_access_minutes:.1f}",
        f"wait={legs.wait_minutes:.1f}",
        f"rail={legs.rail_minutes:.1f}",
    ]
    if legs.transfer_minutes > 0:
        parts.append(f"transfer={legs.transfer_minutes:.1f}")
    parts.append(f"access_out={legs.destination_access_minutes:.1f}")
    return ", ".join(parts)


def format_bus_won_reason(
    bus_min: float, rail_min: float, rail_legs: LegBreakdown
) -> str:
    """Explain why direct_bus was selected over rail.

    Args:
        bus_min: Estimated direct-bus travel minutes.
        rail_min: Estimated rail travel minutes.
        rail_legs: Breakdown of the rejected rail estimate.

    Returns:
        Human-readable explanation string.
    """
    margin = rail_min - bus_min
    detail = format_rail_breakdown(rail_legs)
    return (
        f"Selected direct_bus ({bus_min:.1f} min) over rail "
        f"({rail_min:.1f} min: {detail}) because direct_bus is {margin:.1f} min faster."
    )


def format_rail_won_reason(rail_min: float, bus_min: float) -> str:
    """Explain why rail was selected over the direct-bus alternative.

    Args:
        rail_min: Estimated rail travel minutes.
        bus_min: Estimated direct-bus travel minutes.

    Returns:
        Human-readable explanation string.
    """
    margin = bus_min - rail_min
    return (
        f"Selected rail ({rail_min:.1f} min) over direct_bus "
        f"({bus_min:.1f} min) because rail is {margin:.1f} min faster."
    )
