from sqlalchemy import Boolean, Column, Integer, String

from app.core.database import Base
from app.models.base import TimestampMixin


class Recipient(Base, TimestampMixin):
    __tablename__ = "recipients"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    name = Column(String, nullable=False)
    phone = Column(String, nullable=False, index=True)
    channel = Column(String, default="sms", nullable=False)  # "sms", "whatsapp", "both"
    role = Column(String, default="responder", nullable=False)  # "responder", "supervisor", "incident_commander"
    escalation_level = Column(Integer, default=1, nullable=False)  # 1 = primary, 2 = supervisor/command
    active = Column(Boolean, default=True, nullable=False)
