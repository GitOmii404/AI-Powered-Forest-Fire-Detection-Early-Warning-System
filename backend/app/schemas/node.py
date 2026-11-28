from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict


class NodeBase(BaseModel):
    id: str
    name: str
    latitude: Optional[float] = 19.05
    longitude: Optional[float] = 73.86
    x: Optional[float] = 0.0
    y: Optional[float] = 0.0
    temperature: float = 20.0
    humidity: float = 50.0
    smoke_ppm: float = 10.0
    wind_speed: float = 5.0
    wind_direction: str = "N"
    flame: bool = False
    battery_level: float = 100.0
    status: str = "SAFE"

class NodeCreate(NodeBase):
    pass

class NodeUpdate(BaseModel):
    name: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    x: Optional[float] = None
    y: Optional[float] = None
    temperature: Optional[float] = None
    humidity: Optional[float] = None
    smoke_ppm: Optional[float] = None
    wind_speed: Optional[float] = None
    wind_direction: Optional[str] = None
    flame: Optional[bool] = None
    battery_level: Optional[float] = None
    status: Optional[str] = None

class NodeResponse(NodeBase):
    last_active: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)

