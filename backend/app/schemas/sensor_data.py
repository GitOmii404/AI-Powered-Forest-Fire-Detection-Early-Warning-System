from datetime import datetime

from pydantic import BaseModel, ConfigDict


class SensorDataBase(BaseModel):
    node_id: str
    temperature: float
    humidity: float
    smoke_ppm: float
    wind_speed: float
    wind_direction: str
    flame: bool
    battery_level: float
    status: str

class SensorDataCreate(SensorDataBase):
    pass

class SensorDataResponse(SensorDataBase):
    id: int
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)

