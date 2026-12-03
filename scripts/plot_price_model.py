"""Sanity check for the mock price model: plots one year of prices and prints spot checks.

Run: uv run python scripts/plot_price_model.py
"""

from datetime import date, timedelta
from pathlib import Path

import matplotlib.pyplot as plt

from trip_agent.tools.mock_travel import search_flights, search_hotels, search_trains

OUT = Path(__file__).resolve().parents[1] / "docs" / "price_model_sanity.png"
YEAR = [date(2027, 1, 1) + timedelta(days=i) for i in range(365)]


def cheapest_flight(o: str, d: str, day: date) -> float:
    return search_flights(o, d, day, day + timedelta(days=7))[0].price_per_person_usd


def cheapest_train(o: str, d: str, day: date) -> float:
    return search_trains(o, d, day, day + timedelta(days=3))[0].price_per_person_usd


def hotel_nightly(city: str, stars: int, day: date) -> float:
    return search_hotels(city, day, day + timedelta(days=1), min_stars=stars, max_stars=stars)[0].avg_nightly_usd


def main() -> None:
    series = {
        "Flight JFK->Cancun (RT/person)": [cheapest_flight("JFK", "CUN", d) for d in YEAR],
        "Flight SFO->Lisbon (RT/person)": [cheapest_flight("SFO", "LIS", d) for d in YEAR],
        "Train NYC->Boston (RT/person)": [cheapest_train("new_york", "boston", d) for d in YEAR],
        "Hotel Cancun 4* (nightly)": [hotel_nightly("cancun", 4, d) for d in YEAR],
        "Hotel Lisbon 3* (nightly)": [hotel_nightly("lisbon", 3, d) for d in YEAR],
    }
    fig, axes = plt.subplots(len(series), 1, figsize=(10, 2.2 * len(series)), sharex=True)
    for ax, (label, values) in zip(axes, series.items()):
        ax.plot(YEAR, values, linewidth=1)
        ax.set_title(label, fontsize=9)
        ax.set_ylabel("USD")
    fig.tight_layout()
    OUT.parent.mkdir(exist_ok=True)
    fig.savefig(OUT, dpi=110)
    print(f"Saved {OUT}")

    for label, values in series.items():
        print(f"{label:34s} min {min(values):7.0f}  median {sorted(values)[182]:7.0f}  max {max(values):7.0f}")

    day = date(2027, 2, 10)
    print("\nSpot checks (Feb 10 -> Feb 17, 2027):")
    for o, d in [("JFK", "LAX"), ("JFK", "LHR"), ("SFO", "HND"), ("LIS", "OPO")]:
        opts = search_flights(o, d, day, day + timedelta(days=7))
        print(f"  {o}->{d}: " + ", ".join(f"{f.stops} stops ${f.price_per_person_usd:.0f}" for f in opts))
    print("  Tokyo->Kyoto train:", [f"{t.travel_class} ${t.price_per_person_usd:.0f}" for t in search_trains("tokyo", "kyoto", day, day + timedelta(days=3))])
    print("  Lisbon->Paris train (too far, expect none):", search_trains("lisbon", "paris", day, day + timedelta(days=3)))


if __name__ == "__main__":
    main()
