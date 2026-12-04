from __future__ import annotations

import re


SYSTEM_PROMPTS = {
    "notes_draft": (
        "You draft clinical documentation from the clinician's own notes. "
        "Do not diagnose, prescribe, invent facts, or make treatment decisions. "
        "If information is insufficient, say so. Prompt version: notes_draft_v1."
    ),
}


class FakeAIProvider:
    name = "fake"
    model_name = "fake-1"

    def complete(self, *, system: str, user_content: str) -> tuple[str, int, int]:
        draft = f"[ai-draft]\n{user_content[:1500]}"
        return draft, max(1, len(user_content) // 4), max(1, len(draft) // 4)


def get_ai_provider():
    from django.conf import settings

    if getattr(settings, "AI_PROVIDER", "fake") == "fake":
        return FakeAIProvider()
    return FakeAIProvider()


_ID_PATTERNS = [
    (re.compile(r"\b[A-Z0-9]{2,20}-\d{4,}\b"), "[MRN]"),
    (re.compile(r"\+?\d{10,15}"), "[PHONE]"),
    (re.compile(r"[\w.]+@[\w.]+\.\w+"), "[EMAIL]"),
]


def deidentify(text: str, *, names: list[str] | None = None) -> str:
    out = text
    for pattern, repl in _ID_PATTERNS:
        out = pattern.sub(repl, out)
    for name in names or []:
        if name and len(name) > 2:
            out = re.sub(re.escape(name), "[NAME]", out, flags=re.IGNORECASE)
    return out
