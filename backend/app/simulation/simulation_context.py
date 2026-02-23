"""
Simulation Context for State Admin.

Holds all mutable simulation state in a single, module-level singleton.
Consumers should call get_context() to access or mutate the shared state.

No background tasks. No CareFlow imports. No DB access. No side effects.
"""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum

from app.simulation.season_manager import Season, SeasonManager


class SimulationState(str, Enum):
    """
    Lifecycle states of the simulation.

    STOPPED : Default. Time does not advance. Context holds initial values.
    RUNNING : Time advances on every clock tick.
    PAUSED  : Time is frozen but context values are preserved.
    """

    STOPPED = "STOPPED"
    RUNNING = "RUNNING"
    PAUSED  = "PAUSED"


@dataclass
class SimulationContext:
    """
    Mutable state bag for the State Admin simulation.

    Fields
    ------
    state
        Current lifecycle state. Defaults to STOPPED — nothing runs
        automatically.
    current_simulated_time
        The virtual clock's "now". Defaults to 2026-01-01 00:00:00 so
        the initial season resolves to JAN_APR.
    speed_multiplier
        Simulated seconds that elapse per real second.
        1.0 = real-time. 60.0 = one simulated minute per real second.
    current_season
        The Season derived from current_simulated_time. Always kept in
        sync via sync_season().
    """

    state: SimulationState = SimulationState.STOPPED

    current_simulated_time: datetime = field(
        default_factory=lambda: datetime(2026, 1, 1, 0, 0, 0)
    )

    speed_multiplier: float = 1.0

    current_season: Season = Season.JAN_APR

    # ------------------------------------------------------------------ #
    # State predicates                                                     #
    # ------------------------------------------------------------------ #

    def is_running(self) -> bool:
        """True when time is actively advancing."""
        return self.state == SimulationState.RUNNING

    def is_paused(self) -> bool:
        """True when time is frozen but context is preserved."""
        return self.state == SimulationState.PAUSED

    def is_stopped(self) -> bool:
        """True when the simulation has not been started (or was reset)."""
        return self.state == SimulationState.STOPPED

    # ------------------------------------------------------------------ #
    # Season synchronisation                                               #
    # ------------------------------------------------------------------ #

    def sync_season(self) -> None:
        """
        Re-derive current_season from current_simulated_time.

        Must be called whenever current_simulated_time changes.
        """
        self.current_season = SeasonManager.resolve(self.current_simulated_time)

    def set_season(self, season: Season) -> None:
        """
        Override the current season and jump simulated time to the first
        day of that season's opening month, preserving the current year.

        This keeps current_season and current_simulated_time self-consistent
        without requiring the caller to know the season ↔ month mapping.

        Season → start month
        --------------------
        JAN_APR  → January  (1)
        MAY_AUG  → May      (5)
        SEPT_DEC → September (9)
        """
        _SEASON_START_MONTH: dict[Season, int] = {
            Season.JAN_APR:  1,
            Season.MAY_AUG:  5,
            Season.SEPT_DEC: 9,
        }
        month = _SEASON_START_MONTH[season]
        year  = self.current_simulated_time.year
        self.current_simulated_time = datetime(year, month, 1, 0, 0, 0)
        self.current_season         = season

    # ------------------------------------------------------------------ #
    # Serialisation helper                                                 #
    # ------------------------------------------------------------------ #

    def to_dict(self) -> dict:
        """Return a plain-dict snapshot suitable for JSON serialisation."""
        return {
            "state":                 self.state.value,
            "current_simulated_time": self.current_simulated_time.isoformat(),
            "speed_multiplier":      self.speed_multiplier,
            "current_season":        self.current_season.value,
        }


# ====================================================================== #
# Module-level singleton                                                  #
#                                                                         #
# Import get_context() wherever you need to read or mutate the shared    #
# simulation state.  Do NOT create additional SimulationContext instances #
# in production code — one context per process.                          #
# ====================================================================== #

_context: SimulationContext = SimulationContext()


def get_context() -> SimulationContext:
    """Return the global SimulationContext singleton."""
    return _context


def reset_context() -> None:
    """
    Replace the singleton with a fresh, STOPPED SimulationContext.

    Intended for:
    - Explicit admin resets via the State Admin API.
    - Unit-test tear-down to avoid state leaking between tests.
    """
    global _context
    _context = SimulationContext()
