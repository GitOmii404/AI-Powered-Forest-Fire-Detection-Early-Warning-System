from sqlalchemy import Boolean, Column, Float, ForeignKey, Integer, String
from sqlalchemy.orm import relationship

from app.core.database import Base
from app.models.base import TimestampMixin


class Detection(Base, TimestampMixin):
    __tablename__ = "detections"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    node_id = Column(String, ForeignKey("nodes.id", ondelete="CASCADE"), nullable=False)
    image_url = Column(String, nullable=False)        # Simulated camera snapshot URL
    has_fire = Column(Boolean, default=False, nullable=False)
    has_smoke = Column(Boolean, default=False, nullable=False)
    confidence = Column(Float, default=0.0, nullable=False)
    bounding_boxes = Column(String, nullable=True)     # JSON-serialized list of bbox coordinates

    # Relationships
    node = relationship("Node", back_populates="detections")
