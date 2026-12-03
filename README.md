# Trip Idea agent

A single-turn travel agent. You send one natural-language request; it returns one typed response. That response is either a plan with 3 priced options, the questions it needs answered, a "we don't cover that city" answer, or a clean error.

```
uv run trip-idea 'Relaxing beach week in February under $2000 for two, leaving from JFK. Want a nice hotel.' --pretty
```

## Quick start (about 3 minutes)

Requires [uv](https://docs.astral.sh/uv/getting-started/installation/). uv installs Python 3.12+ itself if needed.

Install uv:

| Shell | Command |
|---|---|
| macOS / Linux (bash, zsh) | `curl -LsSf https://astral.sh/uv/install.sh \| sh` |
| Windows (PowerShell) | `powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 \| iex"` |

**macOS / Linux (bash, zsh):**

```bash
git clone <repo-url> && cd travel_recommendation
uv sync                      # installs dependencies
cp .env.example .env         # then put your ANTHROPIC_API_KEY in .env
uv run trip-idea 'Cheap.' --pretty
uv run trip-idea 'Long weekend in Europe in April, flying from SFO. Walkable city, great food, boutique hotel under $300/night.' --pretty
```

**Windows (PowerShell):**

```powershell
git clone <repo-url>; cd travel_recommendation
uv sync
Copy-Item .env.example .env  # then put your ANTHROPIC_API_KEY in .env
uv run trip-idea 'Cheap.' --pretty
uv run trip-idea 'Long weekend in Europe in April, flying from SFO. Walkable city, great food, boutique hotel under $300/night.' --pretty
```

> **Always put the request in single quotes**, as above. In bash, zsh and PowerShell alike, `$2000` inside double quotes is read as a variable and silently removed, so the agent never sees the budget.

**Other commands** (the same in every shell):

| What | Command |
|---|---|
| Full JSON instead of the summary | drop `--pretty` |
| Offline tests (no key needed) | `uv run pytest` |
| Evals (needs a key) | `uv run python evals/run_evals.py` |
| Evals with the AI judge | `uv run python evals/run_evals.py --judge` |
| Only some eval cases | `uv run python evals/run_evals.py --only cheap,beach_jfk` |

**Changing a setting for one run** (for example a cheaper model):

| Shell | Command |
|---|---|
| bash / zsh | `CLAUDE_MODEL=claude-sonnet-5-5 uv run trip-idea 'Cheap.' --pretty` |
| PowerShell | `$env:CLAUDE_MODEL = 'claude-sonnet-5-5'; uv run trip-idea 'Cheap.' --pretty` |

In PowerShell the setting stays for the rest of that window; run `Remove-Item Env:CLAUDE_MODEL` to undo it. You can also put settings in `.env` instead.

## Provider and configuration

- **Provider:** Anthropic Claude through the official `anthropic` Python SDK. Every API call lives in [src/trip_agent/llm.py](src/trip_agent/llm.py).
- **Model:** `claude-opus-5-5` by default.
- **Web search:** Claude's built-in server-side `web_search` tool, so no second API key is needed.

| Env var | Required | Default | Purpose |
|---|---|---|---|
| `ANTHROPIC_API_KEY` | yes | - | API key; read from `.env` or the shell |
| `CLAUDE_MODEL` | no | `claude-opus-5-5` | Any Claude model id. `claude-sonnet-5-5` / `claude-haiku-5-5` are cheaper |
| `CLAUDE_EFFORT` | no | `medium` | `low` / `medium` / `high` |
| `PRICE_SEED` | no | `0` | Different, but still reproducible, mock prices |
| `SEARCH_CACHE_DIR` | no | `.cache/search` | Web-search results cached per request; `off` disables |
| `TRIP_AGENT_TODAY` | no | real today | Pins "today" so "in February" always means the same dates |

**When things go wrong:** the agent never crashes on API failures. It returns `{"status": "error", "kind": ..., "message": ...}` and the CLI exits with code 1.

| Situation | `kind` |
|---|---|
| Key missing | `missing_api_key` (no network call is made) |
| Key invalid | `auth` |
| Too many requests | `rate_limited` |
| Account out of credits | `billing` |
| No connection | `network` |
| Unknown model | `model_not_found` |
| Model refused | `refusal` |
| Reply doesn't match the schema | `bad_output` |

The SDK's built-in retries (2 attempts on 429/5xx) are the only retries. On Opus 5.5, the API's server-side refusal fallback (`fallbacks="default"`, beta) is turned on.

**Cost per planned request:** about 4 model calls plus up to 5 web searches. Search costs about $0.05 per request; the token cost depends on the model. Requests that stop early to ask questions or say "not covered" cost a single call.

## How it works

A fixed workflow, run by code. The LLM is used in exactly 4 places:

```
request
  -> 1. extract    (LLM, structured output)   free text -> TripRequest
  -> 2. validate   (code)                     -> needs_clarification | not_covered | ResolvedTrip
  -> 3. shortlist  (LLM + web_search)         5 searches x top 5 hits -> 5 covered cities with a vibe_fit score
  -> 4. price      (code, mock tools)         flights, trains, hotels for each city
  -> 5. rank       (code, brute force)        score every transport x hotel combination, return the best 3
  -> 6. compose    (LLM, structured output)   text only: summary, "why", extra caveats
  -> TripIdeaResponse
```

### Tools

| Tool | Real or mock | Where |
|---|---|---|
| Destination research | **Real**: Claude web search. Claude writes 5 queries from trip type, vibe and features, and we keep the top 5 hits per query | [tools/web_search.py](src/trip_agent/tools/web_search.py) |
| Flights | Mock | [tools/mock_travel/flights.py](src/trip_agent/tools/mock_travel/flights.py) |
| Trains | Mock | [tools/mock_travel/trains.py](src/trip_agent/tools/mock_travel/trains.py) |
| Hotels | Mock | [tools/mock_travel/hotels.py](src/trip_agent/tools/mock_travel/hotels.py) |

**About the mock tools**
- They cover 42 cities ([cities.json](src/trip_agent/tools/mock_travel/cities.json)).
- Every price is `base x seasonality x holiday bump x daily noise x random price jumps`, with randomness seeded by route/hotel + date. Prices change through the year like real ones but are identical on every run. The shared model is in [utils/price_dynamics.py](src/trip_agent/utils/price_dynamics.py).
- A year of prices is plotted in [docs/price_model_sanity.png](docs/price_model_sanity.png).
- Flights cost more per km with distance and depend on stops. Trains only run inside Europe, the US Northeast or Japan, up to 1,200 km.
- Hotels: 2 made-up hotels per star level (3–5★) per city, each with amenities, a rating and a walkability score.

### Output contract

[schemas/response.py](src/trip_agent/schemas/response.py) defines `TripIdeaResponse`, a union with 4 `status` values:

| Status | Contents |
|---|---|
| `ok` | `options[3]`, each with destination, why, vibe_fit, transport, hotel, cost breakdown, budget_status and score breakdown; plus `dates`, `travelers`, `party` (adults, children's ages and a plain-English summary), `budget_check`, `assumptions`, `caveats` and `sources` (URLs from the search) |
| `needs_clarification` | `questions` and what was `understood` so far |
| `not_covered` | the `uncovered` city names and a list of covered cities |
| `error` | `kind` and `message` |

All prices in an `ok` response come from code, not from the LLM. The compose step only writes text, and the eval checks that every price can be reproduced by calling the tool again.

### Missing and unclear input: one policy, in code

The rules live in [pipeline/validate.py](src/trip_agent/pipeline/validate.py).

**`not_covered`:** any city the user named (start city, destination, "near X") isn't in the catalog. This is checked first.

**`needs_clarification`:** the request is missing one of:
- the start city, when transport has to be priced. Not needed if the transport is already booked, or if the budget excludes flights and the destination is named.
- timing: no month or dates at all
- number of travellers: never assumed. A clear hint counts ("for two", "anniversary", "family of 4 (kids 6 and 9)", "solo"); a bare "I" or "we" does not.
- any idea of the trip: no destination, and no trip type, vibe or features

Questions come from fixed templates, so `"Cheap."` always gets the same 4 questions.

**Who it's planned for is always stated:** every plan includes `party` (adults, children's ages) and a line such as "Planned for 2 adults and 2 children (ages 6, 9)", so the user can spot a misread count.

**Inferred with a note** in `assumptions`:
- trip length (default 5 nights, 3 for a "long weekend")
- exact dates when only a month is given (around mid-month)
- budget type: a plain "under $X" is compared with the same total the user sees (flights + hotel + the food & activities estimate). "Excluding flights" and "$/night" budgets are compared with just those parts.

**Amenities:** must-haves ("need a pool") filter out hotels. Wishes ("boutique hotel") only raise the comfort score, so a city isn't dropped for lacking them.

**Odd values from the LLM** (a 0 budget, month 13, 0 nights, 7 stars, negative stops) are cleaned up in one place, `sanitize()`, before use. Every change is listed in `assumptions`.

**A named destination** still gets 3 options: the city's best combinations with different hotels.

**Impossible budget:** when nothing fits a hard budget, the agent still answers. It shows the options closest to the budget, marks them `over` and adds a caveat.

## Evals

`uv run python evals/run_evals.py --judge` runs the 15 cases in [evals/cases.json](evals/cases.json):
- the 7 example inputs from the assignment
- 4 copies of those that add the missing piece (start city, month, traveller count)
- 1 case from my own testing: a plain "max $3000" budget, which must be compared with the total shown
- 3 edge cases: city not covered, impossible budget, nonstop-only

It writes [evals/results/report.md](evals/results/report.md) and `results.json`.

| Dimension | How it's scored | Why |
|---|---|---|
| **behavior** | Exact status match. For clarifications, the exact set of question topics | The main product decision: plan, ask or decline |
| **constraints** | Share of the case's checks that pass: month, dates, nights, travellers, region, "near", exclusions, stars, amenities, nightly cap, stops, budget read correctly, over-budget flagged | Whether we did what the user asked |
| **grounding** | Each option's flight/train and hotel price equals a fresh mock-tool call; costs add up; destinations are distinct and in the catalog | Proves the LLM didn't change any numbers |
| **judge** (optional) | Haiku 5.5 rates fit 1–5, scaled to 0–1 | The one thing code can't check: is it a *good* suggestion? |

The report also includes the **strategy experiment**. On the same priced combinations it compares:
- `best_per_destination`: the best combination of each city
- `top10_diverse`: the 10 best combinations overall, then 3 picked for different cities

It runs at shortlist sizes 3 and 5.

### Latest results

From [report.md](evals/results/report.md): `claude-opus-5-5`, medium effort, 15 cases, 139s wall time with 4 cases in parallel.

| behavior | constraints | grounding | judge |
|---|---|---|---|
| 1.00 (15/15) | 1.00 (9/9) | 1.00 (9/9) | 0.53 |

The judge score moves between runs: 0.53 → 0.62 → 0.53 with only small changes. With 9 scored cases and one cheap judge model, treat it as noisy.

**What the eval changed along the way**
- An earlier run scored constraints 0.97 and judge 0.53. It found:
  - Lisbon's start date was 3 days late
  - Europe returned a single city because "boutique" was treated as a must-have
  - single-destination answers repeated the same "why" text for every option

  All three are fixed, and the tests cover them.
- **The judge is the weak dimension, and partly on purpose.** It marks down honest "nothing fits your $500 budget" answers (beach_jfk, contradictory_budget = 0.25) as if they ignored the budget. It isn't calibrated against human labels.

**Strategy experiment.** At the default shortlist of 5, `top10_diverse` gave **fewer** distinct cities in 3 of 6 cases (2 vs 3) and never more: the top 10 fill up with combinations from one city. It scores slightly higher only because it repeats the best city. `best_per_destination` stays the default.

**Shortlist size.** Pricing 5 cities and returning 3 is more robust than pricing 3: when one city has nothing that fits (here, the "max $3000" case), there's still a backup. With 3 cities that case returned only 2; with 5 it returned 3. This decided the default of 5.

## Decision log

- **Code-driven workflow instead of a ReAct loop.** The steps are always the same (understand → check → research → price → rank → explain), so letting the model choose tool order adds cost and variance without benefit. Code calls the mock tools with the limits pulled from the request, and the LLM does the judgment work: extraction, picking destinations, writing.
- **Brute-force ranking instead of an optimizer.** About 3 cities × ~4 transport options × ≤6 hotels is under 100 combinations, so scoring all of them is exact and takes milliseconds. Lagrange multipliers were considered (solve a smooth version, then round), but the problem is small and has yes/no choices. Score = user-weighted sum of price, comfort, vibe fit and travel time, minus an over-budget penalty. The weights come from the extraction step (for example "cheap" raises the price weight).
- **Claude web search instead of Brave.** Same API key and one integration. Results are cached per request so evals are repeatable.
- **Single-turn clarification.** The assignment rules out multi-turn, so "asking" is a response type, not a conversation.
- **Fixed city catalog.** Search can only shortlist cities we can price. If the user names one we can't, they get `not_covered` immediately instead of a made-up price.
- **The LLM never produces numbers in the output.** It's cheaper to guarantee than to test for.

## Known gaps and what I cut

- **Prices are synthetic.** The model is set to match plausible ranges but is not real data. No booking lead time, no cabin classes, no one-way trips.
- **Single trip base.** No multi-city itineraries; "near X" means within 1,500 km of X.
- **The daily-spend estimate is crude:** half the city's 3★ nightly rate per adult per day.
- **Search quality depends on the web.** The shortlist step only accepts catalog cities and only cites URLs that actually appeared in the search hits, but a weak search still gives weaker picks.
- **Latency:** 15–70s per planned request on Opus with medium effort; 5–10s when it asks for clarification. Not tuned.
- **Budgets include the rough food & activities estimate.** This keeps "within budget" consistent with the total shown, but a crude estimate can push a borderline option over. `transport_plus_hotel_usd` shows the bookable part on its own.
- **No retries beyond the SDK's, no logging/tracing, no async.** Explicitly out of scope.
- **The judge is a single cheap model** with no calibration set, and it penalizes honest "impossible budget" answers.

## Project layout

```
src/trip_agent/
  agent.py            plan_trip() / run_pipeline(): the workflow
  cli.py              `trip-idea` command
  config.py, llm.py   settings; the only Anthropic SDK code
  schemas/            request.py (TripRequest), response.py (TripIdeaResponse), llm_outputs.py
  prompts/            extract.md, search.md, shortlist.md, compose.md ({{placeholders}})
  pipeline/           extract, validate, shortlist, pricing, ranking, compose
  tools/              web_search.py (real), mock_travel/ (catalog, flights, trains, hotels)
  utils/              shared helpers: price dynamics, seeded randomness, dates, geo, cache
evals/                cases.json, scorers.py, judge.py, run_evals.py, results/
tests/                offline unit tests (pytest)
scripts/              plot_price_model.py (mock price sanity plot)
```
