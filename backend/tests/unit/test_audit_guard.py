import uuid
from unittest.mock import MagicMock

import pytest
from app.services.audit import AuditService


@pytest.mark.parametrize(
    "key", ["password", "new_password", "token", "reset_token", "secret_x", "pwd_hash"]
)
def test_audit_rejects_secret_like_metadata_keys(key: str) -> None:
    service = AuditService(MagicMock())
    with pytest.raises(ValueError, match="secreto"):
        service.record(
            organization_id=uuid.uuid4(),
            actor_user_id=None,
            action="x.y",
            entity_type="x",
            metadata={key: "valor"},
        )


def test_audit_accepts_plain_metadata() -> None:
    session = MagicMock()
    AuditService(session).record(
        organization_id=uuid.uuid4(),
        actor_user_id=None,
        action="x.y",
        entity_type="x",
        metadata={"count": 2},
    )
    session.add.assert_called_once()
