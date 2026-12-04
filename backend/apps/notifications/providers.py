from __future__ import annotations

from dataclasses import dataclass


@dataclass
class ProviderResult:
    ok: bool
    response_code: str = "200"
    detail: str = ""


class NotificationProvider:
    name = "base"

    def send(self, *, channel: str, recipient: str, subject: str, body: str) -> ProviderResult:
        raise NotImplementedError


class FakeProvider(NotificationProvider):
    """Default for development and tests. Records sends in-memory."""

    name = "fake"
    sent: list[dict] = []

    def send(self, *, channel: str, recipient: str, subject: str, body: str) -> ProviderResult:
        # Guard: no clinical keywords in outbound body
        lowered = body.lower()
        for banned in ("diagnosis", "mg/dl", "positive for", "prescription"):
            if banned in lowered:
                return ProviderResult(ok=False, response_code="422", detail="clinical_content_blocked")
        FakeProvider.sent.append(
            {"channel": channel, "recipient": recipient, "subject": subject, "body": body}
        )
        return ProviderResult(ok=True, response_code="200", detail="fake_ok")


class ConsoleEmailProvider(NotificationProvider):
    name = "console_email"

    def send(self, *, channel: str, recipient: str, subject: str, body: str) -> ProviderResult:
        print(f"[email] to={recipient} subject={subject} body={body}")
        return ProviderResult(ok=True, response_code="200")


def get_provider() -> NotificationProvider:
    from django.conf import settings

    name = getattr(settings, "NOTIFICATION_PROVIDER", "fake")
    if name == "console":
        return ConsoleEmailProvider()
    return FakeProvider()
