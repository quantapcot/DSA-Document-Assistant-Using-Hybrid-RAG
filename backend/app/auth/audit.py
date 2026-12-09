import logging
from uuid import UUID

logger = logging.getLogger("app.auth.audit")


def audit(event: str, *, user_id: UUID | None = None, session_id: UUID | None = None) -> None:
    logger.info("auth_event=%s user_id=%s session_id=%s", event, user_id, session_id)
