from datetime import datetime

from pydantic import BaseModel


class PropagationHistoryResponse(BaseModel):
    id: int
    source_node_id: str
    target_node_id: str
    distance: float
    wind_speed: float
    wind_direction: float
    spread_index: float
    created_at: datetime

    class Config:
        from_attributes = True
        populate_by_name = True
