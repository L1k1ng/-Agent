from __future__ import annotations

import re
from dataclasses import dataclass

from utils.config import Settings


_CODE_FENCE_RE = re.compile(r"```(?:python)?\s*(.*?)```", re.DOTALL | re.IGNORECASE)


@dataclass
class LLMClient:
    settings: Settings

    @property
    def available(self) -> bool:
        return bool(self.settings.openai_api_key)

    def ask(self, prompt: str) -> str:
        """Call OpenAI Chat Completions. Returns an empty string if not configured."""
        if not self.available:
            return ""

        try:
            from openai import OpenAI
        except ImportError as exc:  # pragma: no cover
            raise RuntimeError("openai package is not installed. Run: pip install -r requirements.txt") from exc

        client = OpenAI(api_key=self.settings.openai_api_key)
        response = client.chat.completions.create(
            model=self.settings.openai_model,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "You are a senior Python QA automation engineer. "
                        "Return only executable Python pytest code when asked to generate tests."
                    ),
                },
                {"role": "user", "content": prompt},
            ],
            temperature=0.2,
        )
        return response.choices[0].message.content or ""


def extract_python_code(text: str) -> str:
    """Extract code from a fenced LLM response; fall back to original text."""
    match = _CODE_FENCE_RE.search(text)
    code = match.group(1) if match else text
    return code.strip() + "\n"
