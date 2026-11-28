from sqlalchemy import Boolean, Column, Float, ForeignKey, Integer, String
from sqlalchemy.orm import relationship

from app.core.database import Base
from app.models.base import TimestampMixin


class SensorData(Base, TimestampMixin):
    __tablename__ = "sensor_data"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    node_id = Column(String, ForeignKey("nodes.id", ondelete="CASCADE"), nullable=False)

    # Telemetry metrics
    temperature = Column(Float, nullable=False)      # In Celsius
    humidity = Column(Float, nullable=False)         # Percentage (0-100)
    smoke_ppm = Column(Float, nullable=False)        # Smoke density in ppm
    wind_speed = Column(Float, nullable=False)       # In km/h
    wind_direction = Column(String, nullable=False)  # e.g., "N", "NE", "SSW"
    flame = Column(Boolean, default=False, nullable=False)
    battery_level = Column(Float, default=100.0, nullable=False)
    status = Column(String, default="SAFE", nullable=False)

    # Relationships
    node = relationship("Node", back_populates="sensor_data")

