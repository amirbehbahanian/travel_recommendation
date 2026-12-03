"""Run every case in cases.json through the agent, score it, and write a report.

  uv run python evals/run_evals.py            # all cases
  uv run python evals/run_evals.py --judge    # add the Haiku fit judge
  uv run python evals/run_evals.py --only cheap,beach_jfk

Outputs: evals/results/results.json and evals/results/report.md
"""

import argparse
import json
import statistics
import time
import traceback
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

from judge import judge_fit
from scorers import score_behavior, score_constraints, score_grounding

from trip_agent.agent import DEFAULT_SHORTLIST_SIZE, PipelineTrace, run_pipeline
from trip_agent.config import get_settings
from trip_agent.llm import LLMError
from trip_agent.pipeline.pricing import price_candidates
from trip_agent.pipeline.ranking import STRATEGIES, score_candidates, select
from trip_agent.pipeline.shortlist import shortlist
from trip_agent.schemas.response import ErrorResponse, OkResponse

HERE = Path(__file__).parent
RESULTS = HERE / "results"
TODAY = date(2026, 12, 2)  # pinned so date resolution is reproducible
DIMENSIONS = ["behavior", "constraints", "grounding", "judge"]


def run_case(case: dict, use_judge: bool) -> dict:
    started = time.perf_counter()
    try:
        trace = run_pipeline(case["request"], today=TODAY)
    except Exception as e:  # a crash is a failed case, not a failed eval run
        trace = PipelineTrace(response=ErrorResponse(kind="crash", message=f"{type(e).__name__}: {e}"))
        traceback.print_exc()
    row = {"id": case["id"], "source": case["source"], "request": case["request"], "expected": case["expect_status"]}
    row["got"] = trace.response.status
    row["latency_s"] = round(time.perf_counter() - started, 1)
    row["scores"], row["failures"] = {}, []
    for dim, scorer in [("behavior", score_behavior), ("constraints", score_constraints), ("grounding", score_grounding)]:
        score, notes = scorer(case, trace)
        row["scores"][dim] = score
        row["failures"] += [f"{dim}: {n}" for n in notes]
    row["scores"]["judge"] = None
    if use_judge and isinstance(trace.response, OkResponse):
        try:
            row["scores"]["judge"], row["judge_reason"] = judge_fit(case["request"], trace.response)
        except LLMError as e:
            row["failures"].append(f"judge: {e.message}")
    row["response"] = json.loads(trace.response.model_dump_json())
    row["_trace"] = trace
    return row


def strategy_experiment(rows: list[dict]) -> list[dict]:
    """Compare selection strategies on the same priced combinations, at shortlist sizes 3 and 5."""
    out = []
    for row in rows:
        trace: PipelineTrace = row["_trace"]
        if not isinstance(trace.response, OkResponse) or trace.ranking is None or trace.trip.destinations:
            continue  # only cases where the agent chose destinations itself
        for size in (3, 5):
            ranked = trace.ranking.ranked
            if size != DEFAULT_SHORTLIST_SIZE:
                try:
                    picks = shortlist(trace.trip, row["request"], size).picks
                except LLMError as e:
                    out.append({"case": row["id"], "shortlist_size": size, "error": e.message})
                    continue
                ranked = score_candidates(price_candidates(trace.trip, picks)[0], trace.trip).ranked
            chosen = {s: select(ranked, s) for s in STRATEGIES}
            keys = {s: {(c.candidate.city.id, c.candidate.hotel.hotel.id, c.candidate.transport.description) for c in chosen[s]} for s in STRATEGIES}
            for s in STRATEGIES:
                picks = chosen[s]
                out.append({
                    "case": row["id"],
                    "shortlist_size": size,
                    "strategy": s,
                    "distinct_cities": len({c.candidate.city.id for c in picks}),
                    "mean_score": round(statistics.mean(c.score for c in picks), 3) if picks else None,
                    "mean_total_usd": round(statistics.mean(c.candidate.total_usd for c in picks)) if picks else None,
                    "same_picks_as_other": len(keys[STRATEGIES[0]] & keys[STRATEGIES[1]]),
                })
    return out


def _fmt(v: float | None) -> str:
    return "n/a" if v is None else f"{v:.2f}"


def write_report(rows: list[dict], experiment: list[dict], elapsed: float, use_judge: bool) -> str:
    s = get_settings()
    dims = DIMENSIONS if use_judge else DIMENSIONS[:3]
    lines = [
        "# Eval report",
        "",
        f"Model: `{s.model}` (effort `{s.effort}`) | cases: {len(rows)} | wall time: {elapsed:.0f}s | today pinned to {TODAY}",
        "",
        "## Summary",
        "",
        "| Dimension | Mean | Cases scored | Perfect |",
        "|---|---|---|---|",
    ]
    for d in dims:
        vals = [r["scores"][d] for r in rows if r["scores"][d] is not None]
        mean = statistics.mean(vals) if vals else None
        lines.append(f"| {d} | {_fmt(mean)} | {len(vals)} | {sum(v == 1 for v in vals)} |")
    lines += ["", "## Per case", "", "| Case | Expected | Got | " + " | ".join(dims) + " | Latency |", "|---" * (4 + len(dims)) + "|"]
    for r in rows:
        cells = " | ".join(_fmt(r["scores"][d]) for d in dims)
        lines.append(f"| {r['id']} | {r['expected']} | {r['got']} | {cells} | {r['latency_s']}s |")
    lines += ["", "## Failures", ""]
    failures = [(r["id"], f) for r in rows for f in r["failures"]]
    lines += [f"- **{cid}**: {f}" for cid, f in failures] or ["None."]
    if experiment:
        lines += [
            "",
            "## Strategy experiment: best_per_destination vs top10_diverse",
            "",
            f"Same priced combinations, two ways of choosing 3 options. Shortlist size {DEFAULT_SHORTLIST_SIZE} reuses the run above; "
            "the other size re-runs only the shortlist step (web search is cached).",
            "",
            "| Case | Shortlist | Strategy | Distinct cities | Mean score | Mean total | Same picks |",
            "|---|---|---|---|---|---|---|",
        ]
        for e in experiment:
            if "error" in e:
                lines.append(f"| {e['case']} | {e['shortlist_size']} | error: {e['error']} | | | | |")
                continue
            lines.append(
                f"| {e['case']} | {e['shortlist_size']} | {e['strategy']} | {e['distinct_cities']} | {_fmt(e['mean_score'])} | ${e['mean_total_usd']:,} | {e['same_picks_as_other']}/3 |"
            )
    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--judge", action="store_true", help="Also score fit with a Haiku judge.")
    parser.add_argument("--only", help="Comma-separated case ids.")
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--skip-experiment", action="store_true")
    args = parser.parse_args()

    cases = json.loads((HERE / "cases.json").read_text(encoding="utf-8"))
    if args.only:
        wanted = set(args.only.split(","))
        cases = [c for c in cases if c["id"] in wanted]

    started = time.perf_counter()
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        rows = list(pool.map(lambda c: run_case(c, args.judge), cases))
    experiment = [] if args.skip_experiment else strategy_experiment(rows)
    elapsed = time.perf_counter() - started

    RESULTS.mkdir(exist_ok=True)
    report = write_report(rows, experiment, elapsed, args.judge)
    (RESULTS / "report.md").write_text(report, encoding="utf-8")
    serializable = [{k: v for k, v in r.items() if k != "_trace"} for r in rows]
    (RESULTS / "results.json").write_text(json.dumps({"rows": serializable, "experiment": experiment}, indent=2), encoding="utf-8")
    print(report)


if __name__ == "__main__":
    main()
