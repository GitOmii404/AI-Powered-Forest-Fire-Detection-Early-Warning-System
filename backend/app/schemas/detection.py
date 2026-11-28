from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict


class DetectionBase(BaseModel):
    node_id: str
    image_url: str
    has_fire: bool = False
    has_smoke: bool = False
    confidence: float = 0.0
    bounding_boxes: Optional[str] = None

class DetectionCreate(DetectionBase):
    pass

class DetectionResponse(DetectionBase):
    id: int
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)
