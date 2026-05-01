"""Deterministic seasonal cycle for the Yalahau wetland region.

Replaces Concordia's GenerativeClock with a grounded, deterministic
calendar that tracks the Maya dry/wet seasonal pattern.

The Yalahau region has:
- Dry season: January-May (months 1-5)
- Wet season: June-December (months 6-12)
- Transition zones at boundaries
"""

from __future__ import annotations

import dataclasses
import datetime
import math
from typing import Any

from concordia.typing import entity as entity_lib
from concordia.typing import entity_component


MONTH_NAMES = [
    "", "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
]

# Rainfall pattern (mm/month, approximate for Yalahau)
BASELINE_RAINFALL_MM = {
    1: 40, 2: 25, 3: 20, 4: 30, 5: 70,
    6: 160, 7: 170, 8: 180, 9: 200, 10: 190, 11: 110, 12: 60,
}


@dataclasses.dataclass
class SeasonState:
    """Snapshot of seasonal state."""

    year: int
    month: int
    day: int
    season: str  # "dry", "wet", "transition_to_wet", "transition_to_dry"
    rainfall_mm: float
    temperature_c: float
    day_length_hours: float


class SeasonalCycleComponent(
    entity_component.ContextComponent,
):
    """Tracks the Yalahau seasonal cycle deterministically.

    Provides structured data for other components and a natural-language
    description for the LLM context.
    """

    def __init__(
        self,
        start_year: int = -200,
        start_month: int = 1,
        start_day: int = 1,
        step_duration_days: int = 7,
        drought_severity: float = 0.0,
        pre_act_label: str = "\nSeason and Time",
    ):
        super().__init__()
        self._start_year = start_year
        self._step_duration_days = step_duration_days
        self._drought_severity = drought_severity
        self._pre_act_label = pre_act_label

        # Current date tracking
        self._current_date = datetime.date(
            year=abs(start_year) if start_year >= 0 else 1,
            month=start_month,
            day=start_day,
        )
        self._display_year = start_year
        self._step_count = 0

    # -- Public accessors for other components --

    def get_season(self) -> str:
        """Returns current season category."""
        m = self._current_date.month
        if m in (1, 2, 3, 4):
            return "dry"
        if m == 5:
            return "transition_to_wet"
        if m in (6, 7, 8, 9, 10):
            return "wet"
        if m == 11:
            return "transition_to_dry"
        return "dry"  # December

    def get_month(self) -> int:
        return self._current_date.month

    def get_year(self) -> int:
        return self._display_year

    def get_day(self) -> int:
        return self._current_date.day

    def get_rainfall_factor(self) -> float:
        """Returns 0.0-1.0 normalised rainfall intensity."""
        mm = self.get_rainfall_mm()
        return min(mm / 200.0, 1.0)

    def get_rainfall_mm(self) -> float:
        """Monthly rainfall in mm, adjusted for drought severity."""
        base = BASELINE_RAINFALL_MM.get(self._current_date.month, 100.0)
        drought_reduction = 1.0 - (self._drought_severity * 0.6)
        return max(base * drought_reduction, 0.0)

    def get_temperature_c(self) -> float:
        """Approximate temperature (Celsius) for the Yucatan lowlands."""
        m = self._current_date.month
        # Ranges roughly 24-30C through the year
        return 24.0 + 6.0 * math.sin(math.pi * (m - 1) / 11.0)

    def get_day_length_hours(self) -> float:
        """Approximate day length at ~20.8 N latitude."""
        day_of_year = self._current_date.timetuple().tm_yday
        # Simplified sinusoidal model
        return 12.0 + 1.5 * math.sin(
            2 * math.pi * (day_of_year - 80) / 365.0
        )

    def get_state_snapshot(self) -> SeasonState:
        return SeasonState(
            year=self._display_year,
            month=self._current_date.month,
            day=self._current_date.day,
            season=self.get_season(),
            rainfall_mm=self.get_rainfall_mm(),
            temperature_c=self.get_temperature_c(),
            day_length_hours=self.get_day_length_hours(),
        )

    def clock_now(self) -> datetime.datetime:
        """Returns a datetime for Concordia components that need one."""
        return datetime.datetime(
            year=self._current_date.year,
            month=self._current_date.month,
            day=self._current_date.day,
        )

    # -- Concordia lifecycle hooks --

    def pre_act(self, action_spec: entity_lib.ActionSpec) -> str:
        """Returns a rich natural-language season description for LLM context."""
        s = self.get_state_snapshot()
        season_desc = {
            "dry": "dry season — water is scarce and the soil is parched",
            "wet": "wet season — rains are heavy and wetlands are full",
            "transition_to_wet": (
                "late dry season — the first rains are approaching"
            ),
            "transition_to_dry": (
                "late wet season — rains are diminishing"
            ),
        }
        year_str = (
            f"{abs(s.year)} BCE" if s.year < 0 else f"{s.year} CE"
        )

        drought_note = ""
        if self._drought_severity > 0.3:
            drought_note = (
                " A severe drought grips the region — rainfall is far below normal."
            )
        elif self._drought_severity > 0.1:
            drought_note = " Rainfall has been somewhat below normal this period."

        text = (
            f"{self._pre_act_label}:\n"
            f"It is {MONTH_NAMES[s.month]} {s.day}, Year {year_str}. "
            f"The region is in the {season_desc.get(s.season, s.season)}. "
            f"Monthly rainfall: ~{s.rainfall_mm:.0f} mm. "
            f"Temperature: ~{s.temperature_c:.0f}°C. "
            f"Daylight: ~{s.day_length_hours:.1f} hours."
            f"{drought_note}\n"
        )
        return text

    def post_act(self, action_attempt: str) -> str:
        """Advance time by one step after events resolve."""
        self._step_count += 1
        delta = datetime.timedelta(days=self._step_duration_days)
        old_year = self._current_date.year
        self._current_date += delta
        year_diff = self._current_date.year - old_year
        self._display_year += year_diff
        return ""

    # -- Serialization --

    def get_state(self) -> dict[str, Any]:
        return {
            "current_date_iso": self._current_date.isoformat(),
            "display_year": self._display_year,
            "step_count": self._step_count,
            "drought_severity": self._drought_severity,
        }

    def set_state(self, state: dict[str, Any]) -> None:
        self._current_date = datetime.date.fromisoformat(
            state["current_date_iso"]
        )
        self._display_year = state["display_year"]
        self._step_count = state["step_count"]
        self._drought_severity = state.get(
            "drought_severity", self._drought_severity
        )
