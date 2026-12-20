"""Distance- and station-tier-based public-transport travel-time estimator."""

from dataclasses import replace

from travel_time_estimator.config import EstimationConfig
from travel_time_estimator.geo import StationSpatialIndex, haversine_km
from travel_time_estimator.hub_routing import select_best_hub_rail_estimate
from travel_time_estimator.lookup import SettlementIndex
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
    direct_bus_minutes,
    format_bus_won_reason,
    format_rail_won_reason,
    initial_wait_minutes,
    rail_speed_and_transfer,
)


class TravelTimeEstimator:
    """Estimates door-to-door public transport travel times across Germany."""

    def __init__(
        self,
        settlements: list[Settlement],
        stations: list[Station],
        config: EstimationConfig | None = None,
    ) -> None:
        """Build lookup and spatial indices for fast repeated queries.

        Args:
            settlements: German municipalities to support.
            stations: Railway stations and halts with coordinates and tiers.
            config: Optional custom heuristic parameters.
        """
        self._config = config or EstimationConfig()
        self._settlement_index = SettlementIndex(settlements)
        self._station_index = StationSpatialIndex(stations)
        fv_stations = [
            station
            for station in stations
            if station.tier == StationTier.LONG_DISTANCE
        ]
        self._fv_station_index = (
            StationSpatialIndex(fv_stations) if fv_stations else None
        )

    def find_nearest_station(
        self, latitude: float, longitude: float
    ) -> tuple[Station, float]:
        """Return the closest station and straight-line distance in km.

        Args:
            latitude: Latitude in decimal degrees.
            longitude: Longitude in decimal degrees.

        Returns:
            Tuple of (Station, distance_km).
        """
        return self._station_index.find_nearest(latitude, longitude)

    def estimate_by_name(
        self,
        origin_name: str,
        destination_name: str,
        origin_state: str | None = None,
        destination_state: str | None = None,
    ) -> TravelEstimate:
        """Estimate travel time between two settlements looked up by name.

        Args:
            origin_name: Starting municipality name or alias.
            destination_name: Target municipality name or alias.
            origin_state: Optional two-letter German state code for origin.
            destination_state: Optional two-letter German state code for destination.

        Returns:
            Detailed TravelEstimate including station access and leg breakdown.
        """
        origin = self._settlement_index.resolve(origin_name, state=origin_state)
        destination = self._settlement_index.resolve(
            destination_name, state=destination_state
        )
        return self.estimate(origin, destination)

    def _build_same_place_estimate(
        self, origin: Settlement, destination: Settlement
    ) -> TravelEstimate:
        """Return a zero-minute estimate when origin and destination match."""
        reason = (
            "Origin and destination are the same municipality "
            f"(< {self._config.same_place_threshold_km:.2f} km apart)."
        )
        return TravelEstimate(
            origin=origin,
            destination=destination,
            mode="same_place",
            total_minutes=0.0,
            direct_distance_km=0.0,
            origin_station=None,
            origin_access_km=0.0,
            destination_station=None,
            destination_access_km=0.0,
            rail_distance_km=0.0,
            legs=LegBreakdown(0.0, 0.0, 0.0, 0.0, 0.0, 0.0),
            selection_reason=reason,
        )

    def _resolve_trip_station(
        self, settlement: Settlement, direct_km: float
    ) -> tuple[Station, float]:
        """Choose the best station for a trip, snapping city hubs to FV stops."""
        nearest_station, nearest_km = self.find_nearest_station(
            settlement.latitude, settlement.longitude
        )
        can_snap_fv7 = (
            self._fv_station_index is not None
            and direct_km >= self._config.medium_distance_km
            and nearest_station.tier != StationTier.LONG_DISTANCE
        )
        if not can_snap_fv7:
            return nearest_station, nearest_km
        assert self._fv_station_index is not None
        fv_station, fv_km = self._fv_station_index.find_nearest(
            settlement.latitude, settlement.longitude
        )
        if fv_km <= self._config.fv_hub_snap_km:
            return fv_station, fv_km
        return nearest_station, nearest_km

    def _compute_rail_estimate(
        self,
        origin: Settlement,
        destination: Settlement,
        direct_km: float,
        origin_station: Station,
        origin_access_km: float,
        dest_station: Station,
        dest_access_km: float,
    ) -> TravelEstimate:
        """Compute a rail-based estimate with station access and tier penalties."""
        origin_access = access_minutes(origin_access_km, self._config)
        dest_access = access_minutes(dest_access_km, self._config)
        same_station7 = origin_station.station_id == dest_station.station_id
        if same_station7:
            return TravelEstimate(
                origin=origin,
                destination=destination,
                mode="rail",
                total_minutes=origin_access + dest_access,
                direct_distance_km=direct_km,
                origin_station=origin_station,
                origin_access_km=origin_access_km,
                destination_station=dest_station,
                destination_access_km=dest_access_km,
                rail_distance_km=0.0,
                legs=LegBreakdown(
                    origin_access_minutes=origin_access,
                    wait_minutes=0.0,
                    rail_minutes=0.0,
                    transfer_minutes=0.0,
                    destination_access_minutes=dest_access,
                ),
                selection_reason="Both settlements share the same nearest station.",
                assumptions_note="Distance/station-tier heuristic (approx. ±30-50%).",
            )
        if direct_km >= self._config.medium_distance_km:
            return select_best_hub_rail_estimate(
                origin=origin,
                destination=destination,
                direct_km=direct_km,
                origin_station=origin_station,
                origin_access_km=origin_access_km,
                dest_station=dest_station,
                dest_access_km=dest_access_km,
                fv_index=self._fv_station_index,
                config=self._config,
            )
        rail_straight_km = haversine_km(
            origin_station.latitude,
            origin_station.longitude,
            dest_station.latitude,
            dest_station.longitude,
        )
        speed_kmh, transfer_min = rail_speed_and_transfer(
            rail_straight_km,
            origin_station.tier,
            dest_station.tier,
            self._config,
        )
        rail_track_km = rail_straight_km * self._config.rail_detour_factor
        rail_min = (rail_track_km / speed_kmh) * 60.0
        wait_min = initial_wait_minutes(
            origin_station.tier, dest_station.tier, self._config
        )
        reason = (
            f"Selected rail (direct distance {direct_km:.1f} km exceeds "
            f"{self._config.direct_bus_max_km:.1f} km direct-bus threshold)."
        )
        total = origin_access + wait_min + rail_min + transfer_min + dest_access
        return TravelEstimate(
            origin=origin,
            destination=destination,
            mode="rail",
            total_minutes=total,
            direct_distance_km=direct_km,
            origin_station=origin_station,
            origin_access_km=origin_access_km,
            destination_station=dest_station,
            destination_access_km=dest_access_km,
            rail_distance_km=rail_straight_km,
            legs=LegBreakdown(
                origin_access_minutes=origin_access,
                wait_minutes=wait_min,
                rail_minutes=rail_min,
                transfer_minutes=transfer_min,
                destination_access_minutes=dest_access,
            ),
            selection_reason=reason,
            assumptions_note="Distance/station-tier heuristic (approx. ±30-50%).",
        )

    def estimate(self, origin: Settlement, destination: Settlement) -> TravelEstimate:
        """Estimate public-transport travel time between two Settlement records.

        Args:
            origin: Starting municipality.
            destination: Target municipality.

        Returns:
            TravelEstimate picking the faster of rail or short-hop direct bus.
        """
        direct_km = haversine_km(
            origin.latitude,
            origin.longitude,
            destination.latitude,
            destination.longitude,
        )
        if direct_km < self._config.same_place_threshold_km:
            return self._build_same_place_estimate(origin, destination)
        origin_station, origin_access_km = self._resolve_trip_station(origin, direct_km)
        dest_station, dest_access_km = self._resolve_trip_station(
            destination, direct_km
        )
        rail_estimate = self._compute_rail_estimate(
            origin,
            destination,
            direct_km,
            origin_station,
            origin_access_km,
            dest_station,
            dest_access_km,
        )
        if direct_km <= self._config.direct_bus_max_km:
            bus_min = direct_bus_minutes(direct_km, self._config)
            if bus_min < rail_estimate.total_minutes:
                return TravelEstimate(
                    origin=origin,
                    destination=destination,
                    mode="direct_bus",
                    total_minutes=bus_min,
                    direct_distance_km=direct_km,
                    origin_station=origin_station,
                    origin_access_km=origin_access_km,
                    destination_station=dest_station,
                    destination_access_km=dest_access_km,
                    rail_distance_km=0.0,
                    legs=LegBreakdown(
                        0.0, 0.0, 0.0, 0.0, 0.0, direct_bus_minutes=bus_min
                    ),
                    selection_reason=format_bus_won_reason(
                        bus_min, rail_estimate.total_minutes, rail_estimate.legs
                    ),
                    alternative_mode="rail",
                    alternative_minutes=rail_estimate.total_minutes,
                    assumptions_note="Direct local bus assumed faster than rail.",
                )
            return replace(
                rail_estimate,
                selection_reason=format_rail_won_reason(
                    rail_estimate.total_minutes, bus_min
                ),
                alternative_mode="direct_bus",
                alternative_minutes=bus_min,
            )
        return rail_estimate
