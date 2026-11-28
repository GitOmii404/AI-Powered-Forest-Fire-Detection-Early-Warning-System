from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import relationship

from app.core.database import Base
from app.models.base import TimestampMixin


class Alert(Base, TimestampMixin):
    __tablename__ = "alerts"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    node_id = Column(String, ForeignKey("nodes.id", ondelete="CASCADE"), nullable=False)
    severity = Column(String, nullable=False)          # "INFO", "WARNING", "CRITICAL"
    message = Column(String, nullable=False)           # Alert description
    is_resolved = Column(Boolean, default=False, nullable=False)
    resolved_at = Column(DateTime, nullable=True)

    # Acknowledgment Tracking
    is_acknowledged = Column(Boolean, default=False, nullable=False)
    acknowledged_at = Column(DateTime, nullable=True)
    acknowledged_by = Column(String, nullable=True)

    # Relationships
    node = relationship("Node", back_populates="alerts")
    notification_logs = relationship(
        "NotificationLog",
        back_populates="alert",
        cascade="all, delete-orphan"
    )
