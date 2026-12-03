"""Prompt templates live as .md files next to this module. Placeholders look like {{name}}.

({{ }} rather than $name or {name}, so prices like "$2000" and JSON braces in prompts are safe.)
"""

import re
from pathlib import Path

PROMPT_DIR = Path(__file__).parent
PLACEHOLDER = re.compile(r"\{\{(\w+)\}\}")


def load_prompt(name: str, **values: object) -> str:
    text = (PROMPT_DIR / f"{name}.md").read_text(encoding="utf-8")
    missing = set(PLACEHOLDER.findall(text)) - values.keys()
    if missing:
        raise KeyError(f"Prompt {name!r} needs values for: {sorted(missing)}")
    return PLACEHOLDER.sub(lambda m: str(values[m.group(1)]), text)
