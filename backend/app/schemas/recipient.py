from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field


class RecipientBase(BaseModel):
    name: str = Field(..., description="Full name of recipient")
    phone: str = Field(..., description="Phone number with country code (E.164)")
    channel: Literal["sms", "whatsapp", "both"] = Field("sms", description="Delivery channel")
    role: str = Field("responder", description="Operational role (e.g. responder, supervisor, commander)")
    escalation_level: int = Field(1, ge=1, le=5, description="Escalation tier: 1=first responder, 2=command")
    active: bool = Field(True, description="Whether recipient actively receives notifications")


class RecipientCreate(RecipientBase):
    pass


class RecipientUpdate(BaseModel):
    name: Optional[str] = None
    phone: Optional[str] = None
    channel: Optional[Literal["sms", "whatsapp", "both"]] = None
    role: Optional[str] = None
    escalation_level: Optional[int] = Field(None, ge=1, le=5)
    active: Optional[bool] = None


class RecipientResponse(RecipientBase):
    id: int
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)
