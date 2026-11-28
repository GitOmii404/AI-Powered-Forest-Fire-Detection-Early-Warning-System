from sqlalchemy import Column, ForeignKey, Integer, String
from sqlalchemy.orm import relationship

from app.core.database import Base
from app.models.base import TimestampMixin


class NotificationLog(Base, TimestampMixin):
    __tablename__ = "notification_logs"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    alert_id = Column(Integer, ForeignKey("alerts.id", ondelete="CASCADE"), nullable=False, index=True)
    recipient = Column(String, nullable=False)
    channel = Column(String, nullable=False)  # "sms", "whatsapp", "log"
    status = Column(String, nullable=False)   # "queued", "sent", "delivered", "failed"
    provider_message_id = Column(String, nullable=True)
    error = Column(String, nullable=True)
    escalation_level = Column(Integer, default=1, nullable=False)
    attempt = Column(Integer, default=1, nullable=False)

    # Relationships
    alert = relationship("Alert", back_populates="notification_logs")
