from __future__ import annotations

import logging

logger = logging.getLogger("apps.notifications")


def send_console_notification(*, channel: str, recipient: str, subject: str, body: str) -> None:
    """
    Phase 6 stub. Real SMS/email arrives in Phase 18.
    Never log secrets (TOTP codes, passwords, recovery codes).
    """
    message = f"[notify:{channel}] to={recipient} subject={subject} body={body}"
    logger.info(message)
    print(message)
