# Eval report

Model: `claude-opus-5-5` (effort `medium`) | cases: 13 | wall time: 133s | today pinned to 2026-12-02

## Summary

| Dimension | Mean | Cases scored | Perfect |
|---|---|---|---|
| behavior | 1.00 | 13 | 13 |
| constraints | 1.00 | 8 | 8 |
| grounding | 1.00 | 8 | 8 |
| judge | 0.62 | 8 | 1 |

## Per case

| Case | Expected | Got | behavior | constraints | grounding | judge | Latency |
|---|---|---|---|---|---|---|---|
| beach_jfk | ok | ok | 1.00 | 1.00 | 1.00 | 0.25 | 25.3s |
| europe_no_dates | needs_clarification | needs_clarification | 1.00 | n/a | n/a | n/a | 6.5s |
| family_no_origin | needs_clarification | needs_clarification | 1.00 | n/a | n/a | n/a | 6.5s |
| anniversary_no_origin | needs_clarification | needs_clarification | 1.00 | n/a | n/a | n/a | 6.3s |
| lisbon_nearby | ok | ok | 1.00 | 1.00 | 1.00 | 0.75 | 27.8s |
| tokyo_excl_flights | ok | ok | 1.00 | 1.00 | 1.00 | 0.50 | 18.6s |
| cheap | needs_clarification | needs_clarification | 1.00 | n/a | n/a | n/a | 4.7s |
| anniversary_with_origin | ok | ok | 1.00 | 1.00 | 1.00 | 0.75 | 24.2s |
| family_with_origin | ok | ok | 1.00 | 1.00 | 1.00 | 0.75 | 67.6s |
| europe_with_month | ok | ok | 1.00 | 1.00 | 1.00 | 0.75 | 30.7s |
| not_covered_city | not_covered | not_covered | 1.00 | n/a | n/a | n/a | 5.9s |
| contradictory_budget | ok | ok | 1.00 | 1.00 | 1.00 | 0.25 | 16.0s |
| nonstop_only | ok | ok | 1.00 | 1.00 | 1.00 | 1.00 | 15.1s |

## Failures

None.

## Strategy experiment: best_per_destination vs top10_diverse

Same priced combinations, two ways of choosing 3 options. Shortlist size 5 reuses the run above; the other size re-runs only the shortlist step (web search is cached).

| Case | Shortlist | Strategy | Distinct cities | Mean score | Mean total | Same picks |
|---|---|---|---|---|---|---|
| beach_jfk | 3 | best_per_destination | 3 | 0.54 | $4,092 | 3/3 |
| beach_jfk | 3 | top10_diverse | 3 | 0.54 | $4,092 | 3/3 |
| beach_jfk | 5 | best_per_destination | 3 | 0.54 | $4,092 | 3/3 |
| beach_jfk | 5 | top10_diverse | 3 | 0.54 | $4,092 | 3/3 |
| lisbon_nearby | 3 | best_per_destination | 3 | 0.77 | $1,538 | 2/3 |
| lisbon_nearby | 3 | top10_diverse | 2 | 0.80 | $1,511 | 2/3 |
| lisbon_nearby | 5 | best_per_destination | 3 | 0.78 | $1,538 | 2/3 |
| lisbon_nearby | 5 | top10_diverse | 2 | 0.81 | $1,511 | 2/3 |
| anniversary_with_origin | 3 | best_per_destination | 3 | 0.79 | $3,770 | 2/3 |
| anniversary_with_origin | 3 | top10_diverse | 2 | 0.82 | $3,876 | 2/3 |
| anniversary_with_origin | 5 | best_per_destination | 3 | 0.81 | $3,629 | 3/3 |
| anniversary_with_origin | 5 | top10_diverse | 3 | 0.81 | $3,629 | 3/3 |
| family_with_origin | 3 | best_per_destination | 3 | 0.71 | $4,650 | 2/3 |
| family_with_origin | 3 | top10_diverse | 2 | 0.77 | $4,264 | 2/3 |
| family_with_origin | 5 | best_per_destination | 3 | 0.73 | $4,721 | 2/3 |
| family_with_origin | 5 | top10_diverse | 2 | 0.78 | $4,264 | 2/3 |
| europe_with_month | 3 | best_per_destination | 3 | 0.74 | $3,372 | 2/3 |
| europe_with_month | 3 | top10_diverse | 2 | 0.79 | $3,134 | 2/3 |
| europe_with_month | 5 | best_per_destination | 3 | 0.77 | $2,915 | 2/3 |
| europe_with_month | 5 | top10_diverse | 2 | 0.79 | $2,835 | 2/3 |
