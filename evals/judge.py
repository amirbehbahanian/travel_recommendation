"""Optional LLM-as-judge (Haiku): how well do the suggested trips fit the request? Off by default."""

from pydantic import BaseModel, Field

from trip_agent.llm import parse_structured
from trip_agent.schemas.response import OkResponse

JUDGE_MODEL = "claude-haiku-5-5"
JUDGE_PROMPT = """You grade a travel assistant's answer. Score 1-5 how well the suggested destinations,
hotels and transport fit what the user asked for (vibe, season, travellers, budget handling).
5 = every option is a strong, well-justified fit; 3 = acceptable but generic or one weak option;
1 = options ignore the request. Ignore that prices come from mock data. Be strict and brief."""


class Verdict(BaseModel):
    score: int = Field(description="1 to 5")
    reason: str = Field(description="One sentence.")


def judge_fit(request: str, response: OkResponse) -> tuple[float, str]:
    answer = response.model_dump_json(include={"options", "caveats", "dates", "budget_check"})
    verdict = parse_structured(JUDGE_PROMPT, f"User request:\n{request}\n\nAssistant answer (JSON):\n{answer}", Verdict, model=JUDGE_MODEL)
    score = min(5, max(1, verdict.score))
    return (score - 1) / 4, verdict.reason
