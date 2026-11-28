from datetime import datetime, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_db
from app.models.alert import Alert
from app.models.notification_log import NotificationLog
from app.schemas.alert import AlertAcknowledgeRequest, AlertCreate, AlertResponse, AlertUpdate
from app.schemas.notification_log import NotificationLogResponse
from app.services.alert_service import alert_service

router = APIRouter()


@router.get("/", response_model=List[AlertResponse])
def get_alerts(
    limit: int = Query(50, ge=1, le=200, description="Max alerts to return"),
    offset: int = Query(0, ge=0, description="Alerts to skip"),
    db: Session = Depends(get_db)
):
    """
    Fetch historical system logs and risk alerts with limit/offset pagination.
    """
    return db.query(Alert).order_by(Alert.created_at.desc()).offset(offset).limit(limit).all()


@router.post("/", response_model=AlertResponse, status_code=status.HTTP_201_CREATED)
def create_alert(alert: AlertCreate, db: Session = Depends(get_db)):
    """
    Manually flag or log a new fire alert event and trigger delivery.
    """
    now = datetime.now(timezone.utc)
    new_alert = Alert(
        node_id=alert.node_id,
        severity=alert.severity,
        message=alert.message,
        is_resolved=alert.is_resolved,
        resolved_at=now if alert.is_resolved else None,
        is_acknowledged=alert.is_acknowledged,
        acknowledged_at=alert.acknowledged_at,
        acknowledged_by=alert.acknowledged_by,
        created_at=now
    )
    db.add(new_alert)
    db.commit()
    db.refresh(new_alert)

    # Dispatch notifications for the new alert
    alert_service.dispatch_alert_notifications(new_alert.id, db, target_level=1)
    return new_alert


@router.post("/{alert_id}/acknowledge", response_model=AlertResponse)
def acknowledge_alert(
    alert_id: int,
    request: Optional[AlertAcknowledgeRequest] = None,
    acknowledged_by: Optional[str] = Query(None),
    db: Session = Depends(get_db)
):
    """
    Marks an active alert event as acknowledged by an operator/ranger,
    recording timestamp and operator ID, and halting automatic escalation.
    """
    operator = (
        (request.acknowledged_by if request and request.acknowledged_by else None)
        or acknowledged_by
        or "Operator"
    )
    alert = alert_service.acknowledge_alert(alert_id, db, acknowledged_by=operator)
    if not alert:
        raise HTTPException(status_code=404, detail=f"Alert with ID {alert_id} not found")
    return alert


@router.get("/{alert_id}/notifications", response_model=List[NotificationLogResponse])
def get_alert_notifications(alert_id: int, db: Session = Depends(get_db)):
    """
    Retrieves the delivery audit log and transmission attempts for a specific alert.
    """
    alert = db.query(Alert).filter(Alert.id == alert_id).first()
    if not alert:
        raise HTTPException(status_code=404, detail=f"Alert with ID {alert_id} not found")

    return db.query(NotificationLog).filter(
        NotificationLog.alert_id == alert_id
    ).order_by(NotificationLog.created_at.asc()).all()


@router.patch("/{alert_id}", response_model=AlertResponse)
def update_alert(alert_id: int, alert: AlertUpdate, db: Session = Depends(get_db)):
    """
    Acknowledge or resolve an active alert event.
    """
    db_alert = db.query(Alert).filter(Alert.id == alert_id).first()
    if not db_alert:
        raise HTTPException(status_code=404, detail="Alert not found")

    update_data = alert.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(db_alert, key, value)

    now = datetime.now(timezone.utc)
    if "is_resolved" in update_data:
        db_alert.resolved_at = now if update_data["is_resolved"] else None

    if "is_acknowledged" in update_data:
        if update_data["is_acknowledged"] and not db_alert.acknowledged_at:
            db_alert.acknowledged_at = now

    db_alert.updated_at = now
    db.commit()
    db.refresh(db_alert)
    return db_alert

