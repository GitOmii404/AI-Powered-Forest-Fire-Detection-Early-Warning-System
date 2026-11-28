from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_db, verify_api_key
from app.models.recipient import Recipient
from app.schemas.recipient import RecipientCreate, RecipientResponse, RecipientUpdate

router = APIRouter(dependencies=[Depends(verify_api_key)])


@router.get("/", response_model=List[RecipientResponse])
def list_recipients(
    active: Optional[bool] = Query(None, description="Filter by active status"),
    escalation_level: Optional[int] = Query(None, ge=1, le=5, description="Filter by escalation tier"),
    db: Session = Depends(get_db)
):
    """
    Lists all configured emergency alert recipients.
    Requires valid 'X-API-Key' authentication header.
    """
    query = db.query(Recipient)
    if active is not None:
        query = query.filter(Recipient.active == active)
    if escalation_level is not None:
        query = query.filter(Recipient.escalation_level == escalation_level)
    return query.order_by(Recipient.escalation_level.asc(), Recipient.name.asc()).all()


@router.post("/", response_model=RecipientResponse, status_code=status.HTTP_201_CREATED)
def create_recipient(
    recipient_in: RecipientCreate,
    db: Session = Depends(get_db)
):
    """
    Registers a new alert notification recipient.
    Requires valid 'X-API-Key' authentication header.
    """
    recipient = Recipient(
        name=recipient_in.name,
        phone=recipient_in.phone,
        channel=recipient_in.channel,
        role=recipient_in.role,
        escalation_level=recipient_in.escalation_level,
        active=recipient_in.active
    )
    db.add(recipient)
    db.commit()
    db.refresh(recipient)
    return recipient


@router.get("/{recipient_id}", response_model=RecipientResponse)
def get_recipient(recipient_id: int, db: Session = Depends(get_db)):
    """
    Retrieves details for a specific alert recipient.
    Requires valid 'X-API-Key' authentication header.
    """
    recipient = db.query(Recipient).filter(Recipient.id == recipient_id).first()
    if not recipient:
        raise HTTPException(status_code=404, detail=f"Recipient with ID {recipient_id} not found")
    return recipient


@router.patch("/{recipient_id}", response_model=RecipientResponse)
def update_recipient(
    recipient_id: int,
    recipient_in: RecipientUpdate,
    db: Session = Depends(get_db)
):
    """
    Updates configuration for an existing alert recipient.
    Requires valid 'X-API-Key' authentication header.
    """
    recipient = db.query(Recipient).filter(Recipient.id == recipient_id).first()
    if not recipient:
        raise HTTPException(status_code=404, detail=f"Recipient with ID {recipient_id} not found")

    update_data = recipient_in.model_dump(exclude_unset=True)
    for field, val in update_data.items():
        setattr(recipient, field, val)

    db.commit()
    db.refresh(recipient)
    return recipient


@router.delete("/{recipient_id}", status_code=status.HTTP_200_OK)
def delete_recipient(recipient_id: int, db: Session = Depends(get_db)):
    """
    Removes an alert recipient from the notification directory.
    Requires valid 'X-API-Key' authentication header.
    """
    recipient = db.query(Recipient).filter(Recipient.id == recipient_id).first()
    if not recipient:
        raise HTTPException(status_code=404, detail=f"Recipient with ID {recipient_id} not found")

    db.delete(recipient)
    db.commit()
    return {"status": "success", "message": f"Recipient {recipient_id} deleted"}

