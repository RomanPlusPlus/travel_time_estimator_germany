"""Core domain models for settlements, stations, and travel estimates."""

from dataclasses import dataclass
from enum import Enum


class StationTier(Enum):
    """Service tier of a railway station or halt.

    Mapped from DB VERKEHR values (FV, RV, nur DPN) or from numeric DB
    station categories (1-7) so different providers stay interchangeable.
    """

    LONG_DISTANCE = "long_distance"
    REGIONAL = "regional"
    LOCAL = "local"


@dataclass(frozen=True)
class Settlement:
    """Represents a German municipality (Gemeinde) with coordinates."""

    settlement_id: str
    name: str
    display_name: str
    latitude: float
    longitude: float
    state_code: str
    ags_code: str
    population: int
    alternate_names: tuple[str, ...] = ()


@dataclass(frozen=True)
class Station:
    """Represents a railway station or passenger rail halt."""

    station_id: str
    name: str
    latitude: float
    longitude: float
    tier: StationTier
    traffic_type: str = ""
    category: int | None = None


@dataclass(frozen=True)
class LegBreakdown:
    """Component minutes making up a travel-time estimate."""

    origin_access_minutes: float
    wait_minutes: float
    rail_minutes: float
    transfer_minutes: float
    destination_access_minutes: float
    direct_bus_minutes: float = 0.0


@dataclass(frozen=True)
class RouteStep:
    """One sequential segment in a multi-leg travel-time estimate."""

    kind: str
    from_name: str
    to_name: str
    distance_km: float
    minutes: float

    def to_dict(self) -> dict[str, object]:
        """Serialize this step into a JSON-friendly dictionary."""
        return {
            "kind": self.kind,
            "from_name": self.from_name,
            "to_name": self.to_name,
            "distance_km": round(self.distance_km, 2),
            "minutes": round(self.minutes, 1),
        }


@dataclass(frozen=True)
class TravelEstimate:
    """Full travel-time estimate between two settlements."""

    origin: Settlement
    destination: Settlement
    mode: str
    total_minutes: float
    direct_distance_km: float
    origin_station: Station | None
    origin_access_km: float
    destination_station: Station | None
    destination_access_km: float
    rail_distance_km: float
    legs: LegBreakdown
    selection_reason: str = ""
    alternative_mode: str | None = None
    alternative_minutes: float | None = None
    assumptions_note: str = ""
    route_steps: tuple[RouteStep, ...] = ()

    def to_dict(self) -> dict[str, object]:
        """Serialize the estimate into a JSON-friendly dictionary.

        Returns:
            Dictionary containing key distances, stations, and leg minutes.
        """
        return {
            "origin": self.origin.display_name,
            "origin_state": self.origin.state_code,
            "destination": self.destination.display_name,
            "destination_state": self.destination.state_code,
            "mode": self.mode,
            "total_minutes": round(self.total_minutes, 1),
            "direct_distance_km": round(self.direct_distance_km, 2),
            "origin_station": self.origin_station.name if self.origin_station else None,
            "origin_station_tier": (
                self.origin_station.tier.value if self.origin_station else None
            ),
            "origin_access_km": round(self.origin_access_km, 2),
            "destination_station": (
                self.destination_station.name if self.destination_station else None
            ),
            "destination_station_tier": (
                self.destination_station.tier.value
                if self.destination_station
                else None
            ),
            "destination_access_km": round(self.destination_access_km, 2),
            "rail_distance_km": round(self.rail_distance_km, 2),
            "selection_reason": self.selection_reason,
            "alternative_mode": self.alternative_mode,
            "alternative_minutes": (
                round(self.alternative_minutes, 1)
                if self.alternative_minutes is not None
                else None
            ),
            "legs": {
                "origin_access_minutes": round(self.legs.origin_access_minutes, 1),
                "wait_minutes": round(self.legs.wait_minutes, 1),
                "rail_minutes": round(self.legs.rail_minutes, 1),
                "transfer_minutes": round(self.legs.transfer_minutes, 1),
                "destination_access_minutes": round(
                    self.legs.destination_access_minutes, 1
                ),
                "direct_bus_minutes": round(self.legs.direct_bus_minutes, 1),
            },
            "route_steps": [step.to_dict() for step in self.route_steps],
        }
