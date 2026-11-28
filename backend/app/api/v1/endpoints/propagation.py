from typing import List

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.dependencies import get_db
from app.models.propagation import FirePropagationHistory
from app.schemas.propagation import PropagationHistoryResponse

router = APIRouter()

@router.get("/history", response_model=List[PropagationHistoryResponse])
def get_propagation_history(
    limit: int = Query(50, ge=1, le=200, description="Max propagation records to return"),
    offset: int = Query(0, ge=0, description="Records to skip"),
    db: Session = Depends(get_db)
):
    """
    Retrieves the chronological history of forest fire propagation logs with limit/offset pagination.
    """
    return (
        db.query(FirePropagationHistory)
        .order_by(FirePropagationHistory.created_at.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )
