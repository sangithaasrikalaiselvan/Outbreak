"""
Season Manager for State Admin Simulation.

Defines the three calendar-based seasons used in the outbreak simulation
and provides a pure utility to resolve a season from any datetime.

No CareFlow imports. No DB access. No side effects.
"""

from datetime import datetime
from enum import Enum


class Season(str, Enum):
    """Three non-overlapping seasons that span the full calendar year."""

    JAN_APR  = "JAN_APR"   # January  – April    (months 1-4)
    MAY_AUG  = "MAY_AUG"   # May      – August   (months 5-8)
    SEPT_DEC = "SEPT_DEC"  # September – December (months 9-12)


# Immutable month → Season lookup (1-indexed, covers all 12 months)
_MONTH_TO_SEASON: dict[int, Season] = {
    1:  Season.JAN_APR,
    2:  Season.JAN_APR,
    3:  Season.JAN_APR,
    4:  Season.JAN_APR,
    5:  Season.MAY_AUG,
    6:  Season.MAY_AUG,
    7:  Season.MAY_AUG,
    8:  Season.MAY_AUG,
    9:  Season.SEPT_DEC,
    10: Season.SEPT_DEC,
    11: Season.SEPT_DEC,
    12: Season.SEPT_DEC,
}


class SeasonManager:
    """
    Stateless utility for resolving a Season from a datetime.

    All methods are static — no instantiation required.
    """

    @staticmethod
    def resolve(dt: datetime) -> Season:
        """
        Return the Season that contains the given datetime's month.

        Parameters
        ----------
        dt : datetime
            Any datetime whose month will be used for lookup.

        Returns
        -------
        Season
            The season covering that month.
        """
        return _MONTH_TO_SEASON[dt.month]

    @staticmethod
    def all_seasons() -> list[Season]:
        """Return all defined seasons in calendar order."""
        return [Season.JAN_APR, Season.MAY_AUG, Season.SEPT_DEC]
