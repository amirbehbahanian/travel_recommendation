# Eval report

Model: `claude-opus-5-5` (effort `medium`) | cases: 15 | wall time: 139s | today pinned to 2026-12-02

## Summary

| Dimension | Mean | Cases scored | Perfect |
|---|---|---|---|
| behavior | 1.00 | 15 | 15 |
| constraints | 1.00 | 9 | 9 |
| grounding | 1.00 | 9 | 9 |
| judge | 0.53 | 9 | 0 |

## Per case

| Case | Expected | Got | behavior | constraints | grounding | judge | Latency |
|---|---|---|---|---|---|---|---|
| beach_jfk | ok | ok | 1.00 | 1.00 | 1.00 | 0.25 | 27.8s |
| europe_no_dates | needs_clarification | needs_clarification | 1.00 | n/a | n/a | n/a | 7.4s |
| family_no_origin | needs_clarification | needs_clarification | 1.00 | n/a | n/a | n/a | 6.4s |
| anniversary_no_origin | needs_clarification | needs_clarification | 1.00 | n/a | n/a | n/a | 6.0s |
| lisbon_nearby | needs_clarification | needs_clarification | 1.00 | n/a | n/a | n/a | 9.0s |
| lisbon_nearby_with_count | ok | ok | 1.00 | 1.00 | 1.00 | 0.50 | 51.7s |
| tokyo_excl_flights | ok | ok | 1.00 | 1.00 | 1.00 | 0.50 | 20.1s |
| cheap | needs_clarification | needs_clarification | 1.00 | n/a | n/a | n/a | 5.3s |
| anniversary_with_origin | ok | ok | 1.00 | 1.00 | 1.00 | 0.50 | 21.6s |
| family_with_origin | ok | ok | 1.00 | 1.00 | 1.00 | 0.75 | 28.1s |
| europe_with_month | ok | ok | 1.00 | 1.00 | 1.00 | 0.50 | 57.8s |
| europe_total_budget | ok | ok | 1.00 | 1.00 | 1.00 | 0.75 | 52.0s |
| not_covered_city | not_covered | not_covered | 1.00 | n/a | n/a | n/a | 5.4s |
| contradictory_budget | ok | ok | 1.00 | 1.00 | 1.00 | 0.25 | 14.5s |
| nonstop_only | ok | ok | 1.00 | 1.00 | 1.00 | 0.75 | 13.6s |

## Failures

None.

## Strategy experiment: best_per_destination vs top10_diverse

Same priced combinations, two ways of choosing 3 options. Shortlist size 5 reuses the run above; the other size re-runs only the shortlist step (web search is cached).

| Case | Shortlist | Strategy | Distinct cities | Mean score | Mean total | Same picks |
|---|---|---|---|---|---|---|
| beach_jfk | 3 | best_per_destination | 3 | 0.26 | $4,092 | 3/3 |
| beach_jfk | 3 | top10_diverse | 3 | 0.26 | $4,092 | 3/3 |
| beach_jfk | 5 | best_per_destination | 3 | 0.26 | $4,092 | 3/3 |
| beach_jfk | 5 | top10_diverse | 3 | 0.26 | $4,092 | 3/3 |
| lisbon_nearby_with_count | 3 | best_per_destination | 3 | 0.74 | $1,602 | 3/3 |
| lisbon_nearby_with_count | 3 | top10_diverse | 3 | 0.74 | $1,602 | 3/3 |
| lisbon_nearby_with_count | 5 | best_per_destination | 3 | 0.76 | $1,581 | 3/3 |
| lisbon_nearby_with_count | 5 | top10_diverse | 3 | 0.76 | $1,581 | 3/3 |
| anniversary_with_origin | 3 | best_per_destination | 3 | 0.76 | $3,301 | 1/3 |
| anniversary_with_origin | 3 | top10_diverse | 1 | 0.80 | $3,338 | 1/3 |
| anniversary_with_origin | 5 | best_per_destination | 3 | 0.78 | $3,263 | 2/3 |
| anniversary_with_origin | 5 | top10_diverse | 2 | 0.80 | $3,389 | 2/3 |
| family_with_origin | 3 | best_per_destination | 3 | 0.70 | $4,650 | 2/3 |
| family_with_origin | 3 | top10_diverse | 2 | 0.77 | $4,264 | 2/3 |
| family_with_origin | 5 | best_per_destination | 3 | 0.73 | $4,514 | 2/3 |
| family_with_origin | 5 | top10_diverse | 2 | 0.77 | $4,264 | 2/3 |
| europe_with_month | 3 | best_per_destination | 3 | 0.78 | $3,296 | 2/3 |
| europe_with_month | 3 | top10_diverse | 2 | 0.81 | $3,112 | 2/3 |
| europe_with_month | 5 | best_per_destination | 3 | 0.77 | $2,915 | 3/3 |
| europe_with_month | 5 | top10_diverse | 3 | 0.77 | $2,915 | 3/3 |
| europe_total_budget | 3 | best_per_destination | 2 | 0.81 | $2,865 | 3/3 |
| europe_total_budget | 3 | top10_diverse | 2 | 0.81 | $2,865 | 3/3 |
| europe_total_budget | 5 | best_per_destination | 3 | 0.77 | $2,682 | 2/3 |
| europe_total_budget | 5 | top10_diverse | 2 | 0.80 | $2,711 | 2/3 |
