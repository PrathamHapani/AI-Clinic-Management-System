"""AI helpers (drafts only). Must never create or issue prescriptions."""


def draft_summary_stub(*, text: str) -> str:
    return f"[ai-draft] {text[:200]}"
