"""Shared price dynamics used by every mock provider (flights, trains, hotels).

price = base_price * seasonal * holiday * daily_noise * jumps

- seasonal: smooth yearly cycle peaking at the destination's peak month
- holiday:  fixed bumps for Christmas/New Year and US spring break
- daily_noise: small log-normal wiggle per (item, date)
- jumps: compound Poisson process; each jump adds a spike that decays exponentially
"""

import math
from dataclasses import dataclass
from datetime import date, timedelta

from trip_agent.utils.dates import day_of_year_fraction
from trip_agent.utils.seeded_random import rng_for


@dataclass(frozen=True)
class Dynamics:
    """Knobs for one product type. Scales multiply the city's own season amplitude etc."""

    season_scale: float = 1.0
    noise_sigma: float = 0.08
    jump_rate_per_day: float = 1 / 30
    jump_size_range: tuple[float, float] = (0.15, 0.40)
    jump_decay_days: float = 5.0
    holiday_scale: float = 1.0


def seasonal_factor(d: date, peak_month: int, amplitude: float) -> float:
    """1 + A*cos(2*pi*(t - peak)/12), t = month-like position of the date in the year."""
    t = day_of_year_fraction(d)
    return 1 + amplitude * math.cos(2 * math.pi * (t - (peak_month + 0.5)) / 12)


def holiday_factor(d: date, scale: float = 1.0) -> float:
    """Demand bumps that apply everywhere: Christmas/New Year (+25%) and spring break (+15%)."""
    if (d.month == 12 and d.day >= 20) or (d.month == 1 and d.day <= 3):
        return 1 + 0.25 * scale
    if (d.month == 3 and d.day >= 8) or (d.month == 4 and d.day <= 10):
        return 1 + 0.15 * scale
    return 1.0


def daily_noise(key: str, d: date, sigma: float) -> float:
    return math.exp(rng_for(key, "noise", d.isoformat()).gauss(0, sigma))


def jump_factor(key: str, d: date, dyn: Dynamics) -> float:
    """Sum of decaying spikes from jumps that happened in the recent past.

    Each past day independently has a jump with probability jump_rate_per_day,
    which makes the jump count Poisson-like. A jump of size s that happened k days
    ago contributes s * exp(-k / decay).
    """
    lookback = int(dyn.jump_decay_days * 6)
    total = 0.0
    for k in range(lookback + 1):
        day = d - timedelta(days=k)
        rng = rng_for(key, "jump", day.isoformat())
        if rng.random() < dyn.jump_rate_per_day:
            size = rng.uniform(*dyn.jump_size_range)
            total += size * math.exp(-k / dyn.jump_decay_days)
    return 1 + total


def price_multiplier(key: str, d: date, peak_month: int, season_amplitude: float, dyn: Dynamics) -> float:
    """Combined multiplier for a priced item (route/hotel identified by key) on date d."""
    return (
        seasonal_factor(d, peak_month, season_amplitude * dyn.season_scale)
        * holiday_factor(d, dyn.holiday_scale)
        * daily_noise(key, d, dyn.noise_sigma)
        * jump_factor(key, d, dyn)
    )
