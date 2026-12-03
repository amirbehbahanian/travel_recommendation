# PROCESS

Tool: Claude Code (VS Code extension), one session. Transcript: `transcript.md` (exported with `/export`).
Time spent: 2:30 minutes, 30 minutes more a bit because of debugging

## Annotated highlights

### 1. Checking my reading of the brief

- **What I was trying to do:** I asked Claude to read the assignment page and confirm my understanding: a recommender that asks follow-up questions when info is missing, then plans.
- **What came back:** The first fetch got an empty page (the page is rendered by JavaScript), so it re-read it through the browser. It then pushed back: the brief says **single-turn, no multi-turn conversation**, so "ask follow-ups, then plan" doesn't fit.
- **What I kept:** The correction. "Asking" became a response type (`needs_clarification`), not a dialogue.

### 2. My architecture proposal and the critique

- **What I was trying to do:** I proposed a design: mock flight/train/hotel prices with seasonality plus random jumps; a search tool running 5 keyword combinations × top 5 results; then shortlist 3 → price → a Lagrange-multiplier optimization for the top 10 → the 3 most varied.
- **What came back:** Claude said what was missing from the requirements (eval harness, typed schema, provider docs) and flagged problems in the design:
  - search results may name cities the mocks can't price
  - Lagrange multipliers are overkill for a few dozen yes/no choices
  - "top 10 → 3 most varied" may add nothing with only 3 cities
  - cost alone ignores "nice hotel" and vibe
- **What I kept or changed:**
  - **Cities outside the catalog:** I decided to return `not_covered` immediately. The model had suggested mapping them to supported cities.
  - **Lagrange:** I pushed back that you can solve a smooth version and round, but accepted brute force once it was clear there are only ~100–1,200 combinations.
  - **"Top 10 → 3 most varied":** I didn't accept Claude's claim without proof and made it an experiment in the eval.
  - **Cost-only objective:** I agreed and extended it: the user's own goals (price/comfort/vibe/time weights) are pulled out by the LLM.

### 3. Price model: "is there a model I can use?"

- **What I was trying to do:** find an existing flight/hotel price model and add random jumps to it.
- **What came back:** No public global model exists (only small datasets). It proposed a simple model instead: base by distance (or city cost) × seasonal cosine × holiday bumps × noise × jumps that fade over time, all with fixed seeds. It shared the design before building it, as I had asked.
- **What I kept:** The design, plus the fixed seeds so eval scores don't jump between runs. I reviewed the one-year plot ([docs/price_model_sanity.png](docs/price_model_sanity.png)). The spot checks caught two bugs that were fixed: Lisbon→Porto showed a 1-stop flight, and NYC→Boston train fares were too high.

### 4. Brave vs. Claude search

- **What I was trying to do:** use Brave search (what I believed Claude uses), then asked whether we could instead call the Claude Code program and use its search tool.
- **What came back:** Calling Claude Code from the agent would require reviewers to have Claude Code installed and signed in, and would be slow and fragile. Better option: the API's built-in `web_search` tool, which uses the same key.
- **What I kept:** Claude's built-in web search, with a disk cache so evals repeat.

### 5. "Have a utils folder and avoid writing reusable code twice" (mid-task correction)

- **What I was trying to do:** keep the code easy to maintain while it was being written.
- **What came back:** Seeding, seasonality/jumps, distance and dates went into `utils/` once, and flights/trains/hotels call one `price_multiplier`. Later the amenity list, which existed in two places, was cut down to a single definition.
- **What I kept:** All of it. also requested to address return [] and none and behavior caused by it.

### 6. Planning everything up front

- **What I was trying to do:** "plan the entire remaining project and do it all".
- **What came back:** A plan (in plan mode) for a fixed, code-driven workflow where the LLM is used in 4 places and code calls the mock tools, plus the eval dimensions and the strategy experiment.
- **What I kept:** Approved as written. the more deterministic design was a more sutable design for the limited time and to control tool behavior.

### 7. A failing test exposed a product decision (budget scope)

- **What happened:** A ranking test failed. No Caribbean week for 2 people came in under $3,000, because the total included the food & activities estimate.
- **First decision (Claude's):** A plain "under $2000" means flights + hotel (`transport_and_hotel`). Only an explicit "all-in" includes spending.
- **Reversed later by me:** Running the CLI myself, I saw a Lisbon option shown at $3,243 total and marked "within" a "max $3000" budget. The rule was internally consistent but confusing, and the judge had flagged the same thing. Now every plain budget is compared with the total the user sees, spending estimate included.-

### 8. The first live run: ranking picked a $5.5k option for a $2k budget

- **What happened:** When no option fit a hard budget, the "nice hotel" comfort score beat the capped over-budget penalty and a 5★ Punta Cana option ranked high.
- **Fix:** When nothing fits, the penalty is uncapped so the options closest to the budget win, and a test now checks this. The same run showed the text quoting cents; the prompt now says to round.

### 9. Letting the eval drive fixes (and testing my "top 10 → most varied" idea)

- **What happened:** The first full eval run scored behavior 1.00, constraints 0.97 and judge 0.53.
- **The failures and the judge's comments showed real bugs:**
  - Lisbon started on Oct 16 instead of the day the wedding ended
  - "boutique" was treated as a must-have, so Europe returned a single city
  - when all 3 options were in one city, they all got the same "why" text
- **Fixes:**
  - an extraction rule for trips added after a dated event
  - required vs. preferred amenities
  - price 5 cities and return 3 (chosen from the experiment data)
  - single-destination answers show 3 different hotels
  - the written text is matched to options by number, not by city
- **Result:** every deterministic dimension at 1.00, judge 0.62.
- **My hypothesis:** the experiment showed "top 10 → 3 most varied" gives _fewer_ distinct cities (2 vs 3) in 4 of 5 cases, so `best_per_destination` stays the default.

### 10. "Make sure empty lists and None returns don't cause unexpected behavior"

- **What I was trying to do:** harden the code before submitting.
- **What came back:** An audit of every place that returns `[]` or `None`. It found 9 problems, including two crashes: division by zero on a $0 budget, and a crash on month 13. Others were misleading: 0 nights or 7 stars emptied every city with the wrong caveat.
- **Fix:** one `sanitize()` step that cleans up LLM values (each change listed in `assumptions`), the destination-equals-start-city case, recovery from a corrupt cache file, and a catch-all that turns any bug into `status: error`. There are 7 new tests.

### 11. Running it myself: the budget status and the traveller count

- **What I saw:** Running the CLI by hand turned up three problems:
  - My first try lost the budget entirely: PowerShell turned `"...$2000..."` into an empty variable. The agent noticed and flagged it, but the README examples were wrong for Windows, so I had them rewritten with single quotes and separate PowerShell commands.
  - A "max $3000" plan showed a $3,243 total marked "within".
  - The agent assumed 2 adults whenever the count was missing.
- **Decisions:**
  - Plain budgets are now compared with the total the user sees.
  - The traveller count is never assumed. A real product asks for it, so it's now a clarification question, and every plan states who it's for ("Planned for 2 adults and 2 children (ages 6, 9)").
  - The eval gained cases for both (15 cases now). Everything deterministic is still 1.00.

## Reflection

- **Overall approach.** Planned first, stayed in tight control of the architecture choices (search provider, optimizer, objectives, utils), and let the agent drive the implementation. Reviewed the design at each checkpoint.
- **What I reviewed by hand vs. trusted.** skimmed through the code and noticed the [] and None returns.
- **What I'd do differently.** would probably define the initial evaluation of prompt more deterministically to make the behavior more controlled.
- **If this ran at 10k requests/hour:**
  - **Model mix:** a cheap model (Haiku) for extraction and the compose text; a stronger model only for the shortlist.
  - **Prompt caching:** cache the long, fixed prompt parts (catalog, instructions).
  - **Search:** cache results by (vibe, region, month) instead of the raw request text, and precompute destination profiles offline so most requests need no live search.
  - **Pricing:** cache or precompute price tables; real providers would need timeouts, fallbacks and partial results.
  - **Evals:** run them in CI on every prompt change with the cached search fixtures, track cost and latency per request, and sample production traffic for the judge, calibrated against a small human-labelled set.
  - **Latency:** run the per-city pricing in parallel, and stream the answer back.
