"""
Simulation Clock for State Admin.

Advances the simulated time stored inside a SimulationContext.
Only moves time forward when the context state is RUNNING.

No background threads. No scheduling. No CareFlow imports.
No DB access. No side effects beyond mutating the injected context.

Typical usage
-------------
The caller holds a wall-clock reference and calls tick() whenever it
wants to drive the simulation forward:

    clock = SimulationClock()
    ...
    clock.tick(real_seconds_elapsed=0.25)   # called on each poll/loop

The clock converts real seconds → simulated seconds using the
speed_multiplier stored on the context.
"""

from datetime import datetime, timedelta
from typing import Optional

from app.simulation.simulation_context import (
    SimulationContext,
    SimulationState,
    get_context,
)


class SimulationClock:
    """
    Tick-driven clock that advances a SimulationContext's virtual time.

    Parameters
    ----------
    context : SimulationContext, optional
        Explicit context to drive.  Defaults to the module-level
        singleton returned by get_context().
        Pass a custom instance in tests to avoid global state mutation.
    """

    def __init__(self, context: Optional[SimulationContext] = None) -> None:
        self._ctx: SimulationContext = (
            context if context is not None else get_context()
        )

    # ------------------------------------------------------------------ #
    # Core tick                                                            #
    # ------------------------------------------------------------------ #

    def tick(self, real_seconds_elapsed: float) -> None:
        """
        Attempt to advance simulated time.

        Immediately returns without mutating anything when:
        - state is STOPPED
        - state is PAUSED

        When state is RUNNING:
        - Computes simulated_delta = real_seconds_elapsed × speed_multiplier
        - Advances current_simulated_time by that delta
        - Re-syncs current_season via context.sync_season()

        Parameters
        ----------
        real_seconds_elapsed : float
            Real wall-clock seconds since the previous tick.  Must be >= 0.

        Raises
        ------
        ValueError
            If real_seconds_elapsed is negative.
        """
        if real_seconds_elapsed < 0:
            raise ValueError(
                f"real_seconds_elapsed must be >= 0, got {real_seconds_elapsed}"
            )

        if self._ctx.state != SimulationState.RUNNING:
            # STOPPED or PAUSED — no time passes
            return

        simulated_delta: float = real_seconds_elapsed * self._ctx.speed_multiplier
        self._ctx.current_simulated_time += timedelta(seconds=simulated_delta)
        self._ctx.sync_season()

    # ------------------------------------------------------------------ #
    # Speed control                                                        #
    # ------------------------------------------------------------------ #

    def set_speed(self, multiplier: float) -> None:
        """
        Adjust the speed multiplier on the context.

        Can be called regardless of the current simulation state.

        Parameters
        ----------
        multiplier : float
            Simulated seconds per real second.  Must be > 0.
            Examples:
              1.0   → real-time
              60.0  → 1 real second = 1 simulated minute
              3600.0→ 1 real second = 1 simulated hour

        Raises
        ------
        ValueError
            If multiplier is zero or negative.
        """
        if multiplier <= 0:
            raise ValueError(
                f"speed_multiplier must be > 0, got {multiplier}"
            )
        self._ctx.speed_multiplier = multiplier

    @property
    def speed(self) -> float:
        """Current speed multiplier (read-only shortcut)."""
        return self._ctx.speed_multiplier

    # ------------------------------------------------------------------ #
    # Informational                                                        #
    # ------------------------------------------------------------------ #

    def simulated_now(self) -> datetime:
        """Return the current simulated datetime from the context."""
        return self._ctx.current_simulated_time

    def snapshot(self) -> dict:
        """Return a plain-dict snapshot of the current clock state."""
        return self._ctx.to_dict()

    def __repr__(self) -> str:
        return (
            f"SimulationClock("
            f"state={self._ctx.state.value!r}, "
            f"simulated_time={self._ctx.current_simulated_time.isoformat()!r}, "
            f"speed={self._ctx.speed_multiplier}x"
            f")"
        )
