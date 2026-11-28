from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict


class NotificationLogResponse(BaseModel):
    id: int
    alert_id: int
    recipient: str
    channel: str
    status: str
    provider_message_id: Optional[str] = None
    error: Optional[str] = None
    escalation_level: int
    attempt: int
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)
