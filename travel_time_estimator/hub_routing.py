"""Explicit FV-hub and regional-feeder candidate scoring (STAGE_5)."""
# TODO: This module exceeds 300 lines; consider extracting step-building helpers.

from dataclasses import dataclass

from travel_time_estimator.config import EstimationConfig
from travel_time_estimator.geo import StationSpatialIndex, haversine_km
from travel_time_estimator.models import (
    LegBreakdown,
    RouteStep,
    Settlement,
    Station,
    StationTier,
    TravelEstimate,
)
from travel_time_estimator.scoring import (
    access_minutes,
    distance_transfer_penalty_minutes,
    initial_wait_minutes,
    rail_speed_and_transfer,
)


@dataclass(frozen=True)
class _EndpointOption:
    """One way to enter or leave the trunk rail network at an endpoint."""

    boundary_station: Station
    access_km: float
    access_minutes: float
    trunk_station: Station
    feeder_km: float = 0.0
    feeder_minutes: float = 0.0
    transfer_minutes: float = 0.0


def _access_kind(distance_km: float, config: EstimationConfig) -> str:
    """Return 'walk' within walk_threshold_km or 'bus' beyond it."""
    return "walk" if distance_km <= config.walk_threshold_km else "bus"


def _feeder_rail_minutes(distance_km: float, config: EstimationConfig) -> float:
    """Estimate regional feeder train minutes for a given straight-line km."""
    track_km = distance_km * config.feeder_detour_factor
    return (track_km / config.feeder_rail_kmh) * 60.0


def _build_endpoint_options(
    settlement: Settlement,
    nearest_station: Station,
    nearest_km: float,
    fv_index: StationSpatialIndex | None,
    config: EstimationConfig,
) -> list[_EndpointOption]:
    """Build direct, rail-feeder, and direct-to-FV-bus endpoint options."""
    base_access = access_minutes(nearest_km, config)
    options = [
        _EndpointOption(
            boundary_station=nearest_station,
            access_km=nearest_km,
            access_minutes=base_access,
            trunk_station=nearest_station,
        )
    ]
    can_expand_fv7 = (
        fv_index is not None and nearest_station.tier != StationTier.LONG_DISTANCE
    )
    if not can_expand_fv7:
        return options
    assert fv_index is not None
    fv_candidates = fv_index.find_k_nearest(
        settlement.latitude,
        settlement.longitude,
        k=config.fv_hub_candidates_k,
        max_distance_km=config.fv_hub_search_km,
    )
    for fv_station, fv_km in fv_candidates:
        options.append(
            _EndpointOption(
                boundary_station=fv_station,
                access_km=fv_km,
                access_minutes=access_minutes(fv_km, config),
                trunk_station=fv_station,
            )
        )
        feeder_km = haversine_km(
            nearest_station.latitude,
            nearest_station.longitude,
            fv_station.latitude,
            fv_station.longitude,
        )
        if feeder_km > 0.0:
            options.append(
                _EndpointOption(
                    boundary_station=nearest_station,
                    access_km=nearest_km,
                    access_minutes=base_access,
                    trunk_station=fv_station,
                    feeder_km=feeder_km,
                    feeder_minutes=_feeder_rail_minutes(feeder_km, config),
                    transfer_minutes=config.feeder_transfer_minutes,
                )
            )
    return options


def _build_steps(
    origin: Settlement,
    destination: Settlement,
    orig_opt: _EndpointOption,
    dest_opt: _EndpointOption,
    wait_min: float,
    trunk_km: float,
    trunk_min: float,
    trunk_transfer_min: float,
    config: EstimationConfig,
) -> tuple[RouteStep, ...]:
    """Assemble the sequential RouteStep list for a candidate trip."""
    steps: list[RouteStep] = [
        RouteStep(
            _access_kind(orig_opt.access_km, config),
            origin.display_name,
            orig_opt.boundary_station.name,
            orig_opt.access_km,
            orig_opt.access_minutes,
        ),
        RouteStep(
            "wait",
            orig_opt.boundary_station.name,
            orig_opt.boundary_station.name,
            0.0,
            wait_min,
        ),
    ]
    if orig_opt.feeder_minutes > 0.0:
        steps.append(
            RouteStep(
                "regional_rail",
                orig_opt.boundary_station.name,
                orig_opt.trunk_station.name,
                orig_opt.feeder_km,
                orig_opt.feeder_minutes,
            )
        )
        steps.append(
            RouteStep(
                "transfer",
                orig_opt.trunk_station.name,
                orig_opt.trunk_station.name,
                0.0,
                orig_opt.transfer_minutes,
            )
        )
    steps.append(
        RouteStep(
            "trunk_rail",
            orig_opt.trunk_station.name,
            dest_opt.trunk_station.name,
            trunk_km,
            trunk_min,
        )
    )
    if trunk_transfer_min > 0.0:
        steps.append(
            RouteStep(
                "transfer",
                dest_opt.trunk_station.name,
                dest_opt.trunk_station.name,
                0.0,
                trunk_transfer_min,
            )
        )
    if dest_opt.feeder_minutes > 0.0:
        steps.append(
            RouteStep(
                "transfer",
                dest_opt.trunk_station.name,
                dest_opt.trunk_station.name,
                0.0,
                dest_opt.transfer_minutes,
            )
        )
        steps.append(
            RouteStep(
                "regional_rail",
                dest_opt.trunk_station.name,
                dest_opt.boundary_station.name,
                dest_opt.feeder_km,
                dest_opt.feeder_minutes,
            )
        )
    steps.append(
        RouteStep(
            _access_kind(dest_opt.access_km, config),
            dest_opt.boundary_station.name,
            destination.display_name,
            dest_opt.access_km,
            dest_opt.access_minutes,
        )
    )
    return tuple(steps)


def _format_hub_reason(
    direct_km: float,
    orig_opt: _EndpointOption,
    dest_opt: _EndpointOption,
    config: EstimationConfig,
) -> str:
    """Build a concise explanation describing the chosen hub/feeder route."""
    uses_feeder7 = orig_opt.feeder_minutes > 0.0 or dest_opt.feeder_minutes > 0.0
    if uses_feeder7:
        return (
            f"Selected hub-and-feeder rail via {orig_opt.trunk_station.name} -> "
            f"{dest_opt.trunk_station.name} (direct distance {direct_km:.1f} km)."
        )
    return (
        f"Selected rail (direct distance {direct_km:.1f} km exceeds "
        f"{config.direct_bus_max_km:.1f} km direct-bus threshold)."
    )


def _resolve_trunk_speed_and_transfer(
    trunk_km: float,
    orig_opt: _EndpointOption,
    dest_opt: _EndpointOption,
    has_fv_network7: bool,
    config: EstimationConfig,
) -> tuple[float, float]:
    """Price trunk rail speed honestly without assuming ICE into local halts."""
    both_fv7 = (
        orig_opt.trunk_station.tier == StationTier.LONG_DISTANCE
        and dest_opt.trunk_station.tier == StationTier.LONG_DISTANCE
    )
    if has_fv_network7 and not both_fv7 and trunk_km >= config.long_distance_km:
        # Taking non-FV stations all the way on a long trip means regional rail speed
        # and at least one feeder transfer per non-FV endpoint.
        non_fv_count = int(
            orig_opt.trunk_station.tier != StationTier.LONG_DISTANCE
        ) + int(dest_opt.trunk_station.tier != StationTier.LONG_DISTANCE)
        return (
            config.medium_regional_rail_kmh,
            non_fv_count * config.feeder_transfer_minutes,
        )
    return rail_speed_and_transfer(
        trunk_km,
        orig_opt.trunk_station.tier,
        dest_opt.trunk_station.tier,
        config,
    )


def _score_candidate(
    origin: Settlement,
    destination: Settlement,
    direct_km: float,
    orig_opt: _EndpointOption,
    dest_opt: _EndpointOption,
    has_fv_network7: bool,
    config: EstimationConfig,
) -> TravelEstimate:
    """Score a single (origin option, destination option) rail candidate."""
    trunk_km = haversine_km(
        orig_opt.trunk_station.latitude,
        orig_opt.trunk_station.longitude,
        dest_opt.trunk_station.latitude,
        dest_opt.trunk_station.longitude,
    )
    speed_kmh, trunk_transfer = _resolve_trunk_speed_and_transfer(
        trunk_km, orig_opt, dest_opt, has_fv_network7, config
    )
    trunk_transfer += distance_transfer_penalty_minutes(trunk_km, config)
    trunk_min = (trunk_km * config.rail_detour_factor / speed_kmh) * 60.0
    uses_explicit_feeder7 = (
        orig_opt.feeder_minutes > 0.0 or dest_opt.feeder_minutes > 0.0
    )
    # Per 261220_2239_STAGE_5_AI_3: avoid double-counting rural destination wait.
    wait_min = (
        config.station_wait_minutes[orig_opt.boundary_station.tier]
        if uses_explicit_feeder7
        else initial_wait_minutes(
            orig_opt.boundary_station.tier, dest_opt.boundary_station.tier, config
        )
    )
    rail_min = orig_opt.feeder_minutes + trunk_min + dest_opt.feeder_minutes
    transfer_min = (
        orig_opt.transfer_minutes + trunk_transfer + dest_opt.transfer_minutes
    )
    total = (
        orig_opt.access_minutes
        + wait_min
        + rail_min
        + transfer_min
        + dest_opt.access_minutes
    )
    steps = _build_steps(
        origin,
        destination,
        orig_opt,
        dest_opt,
        wait_min,
        trunk_km,
        trunk_min,
        trunk_transfer,
        config,
    )
    return TravelEstimate(
        origin=origin,
        destination=destination,
        mode="rail",
        total_minutes=total,
        direct_distance_km=direct_km,
        origin_station=orig_opt.boundary_station,
        origin_access_km=orig_opt.access_km,
        destination_station=dest_opt.boundary_station,
        destination_access_km=dest_opt.access_km,
        rail_distance_km=orig_opt.feeder_km + trunk_km + dest_opt.feeder_km,
        legs=LegBreakdown(
            origin_access_minutes=orig_opt.access_minutes,
            wait_minutes=wait_min,
            rail_minutes=rail_min,
            transfer_minutes=transfer_min,
            destination_access_minutes=dest_opt.access_minutes,
        ),
        selection_reason=_format_hub_reason(direct_km, orig_opt, dest_opt, config),
        assumptions_note="Distance/station-tier heuristic (approx. ±30-50%).",
        route_steps=steps,
    )


def select_best_hub_rail_estimate(
    origin: Settlement,
    destination: Settlement,
    direct_km: float,
    origin_station: Station,
    origin_access_km: float,
    dest_station: Station,
    dest_access_km: float,
    fv_index: StationSpatialIndex | None,
    config: EstimationConfig,
) -> TravelEstimate:
    """Evaluate direct and FV-hub/feeder candidates and return the fastest one."""
    origin_options = _build_endpoint_options(
        origin, origin_station, origin_access_km, fv_index, config
    )
    dest_options = _build_endpoint_options(
        destination, dest_station, dest_access_km, fv_index, config
    )
    best: TravelEstimate | None = None
    for orig_opt in origin_options:
        for dest_opt in dest_options:
            same_trunk7 = (
                orig_opt.trunk_station.station_id == dest_opt.trunk_station.station_id
            )
            if same_trunk7:
                continue
            candidate = _score_candidate(
                origin,
                destination,
                direct_km,
                orig_opt,
                dest_opt,
                fv_index is not None,
                config,
            )
            if best is None or candidate.total_minutes < best.total_minutes:
                best = candidate
    assert best is not None
    return best
