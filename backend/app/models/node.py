from sqlalchemy import Boolean, Column, DateTime, Float, String
from sqlalchemy.orm import relationship

from app.core.database import Base
from app.models.base import TimestampMixin


class Node(Base, TimestampMixin):
    __tablename__ = "nodes"

    id = Column(String, primary_key=True, index=True)  # E.g., "node-1"
    name = Column(String, nullable=False)              # E.g., "North Ridge Sector"
    latitude = Column(Float, nullable=True, default=19.05)
    longitude = Column(Float, nullable=True, default=73.86)
    x = Column(Float, nullable=True, default=0.0)
    y = Column(Float, nullable=True, default=0.0)
    temperature = Column(Float, default=20.0, nullable=False)
    humidity = Column(Float, default=50.0, nullable=False)
    smoke_ppm = Column(Float, default=10.0, nullable=False)
    wind_speed = Column(Float, default=5.0, nullable=False)
    wind_direction = Column(String, default="N", nullable=False)
    flame = Column(Boolean, default=False, nullable=False)
    battery_level = Column(Float, default=100.0, nullable=False)
    status = Column(String, default="SAFE", nullable=False)  # "SAFE", "WARNING", "FIRE", "OFFLINE"
    last_active = Column(DateTime, nullable=True)

    # Relationships
    sensor_data = relationship("SensorData", back_populates="node", cascade="all, delete-orphan")
    alerts = relationship("Alert", back_populates="node", cascade="all, delete-orphan")
    detections = relationship("Detection", back_populates="node", cascade="all, delete-orphan")

