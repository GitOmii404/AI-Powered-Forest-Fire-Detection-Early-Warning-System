from datetime import datetime

from sqlalchemy import Column, DateTime, Float, Integer, String

from app.core.database import Base


class FirePropagationHistory(Base):
    __tablename__ = "fire_propagation_history"

    id = Column(Integer, primary_key=True, index=True)
    source_node_id = Column(String, index=True, nullable=False)
    target_node_id = Column(String, index=True, nullable=False)
    distance = Column(Float, nullable=False)
    wind_speed = Column(Float, nullable=False)
    wind_direction = Column(Float, nullable=False)
    spread_index = Column(Float, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
