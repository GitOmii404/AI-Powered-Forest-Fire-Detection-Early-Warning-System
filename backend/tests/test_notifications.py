"""
Unit and Integration Tests for Real Notification Pipeline, Providers,
Recipient Directory, Delivery Tracking, and Alert Escalation (Chunk 5).
"""

from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import app.services.alert_service as alert_service_module
from app.core.config import settings
from app.core.database import Base
from app.core.dependencies import get_db
from app.main import app as fastapi_app
from app.models.alert import Alert
from app.models.detection import Detection  # noqa: F401
from app.models.node import Node  # noqa: F401
from app.models.notification_log import NotificationLog
from app.models.propagation import FirePropagationHistory  # noqa: F401
from app.models.recipient import Recipient
from app.models.sensor_data import SensorData  # noqa: F401
from app.services.alert_service import (
    DeliveryResult,
    LogProvider,
    NotificationProvider,
    TwilioSmsProvider,
    WhatsAppProvider,
    alert_service,
)

# Test in-memory database setup with StaticPool so all connections share the DB
test_engine = create_engine(
    "sqlite:///:memory:",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool
)
TestingSession = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)


@pytest.fixture(autouse=True)
def patch_session_local(monkeypatch):
    monkeypatch.setattr(alert_service_module, "SessionLocal", TestingSession)


@pytest.fixture
def db_session():
    Base.metadata.create_all(bind=test_engine)
    db = TestingSession()
    try:
        yield db
    finally:
        db.close()
        Base.metadata.drop_all(bind=test_engine)


@pytest.fixture
def client(db_session):
    def override_get_db():
        try:
            yield db_session
        finally:
            pass

    fastapi_app.dependency_overrides[get_db] = override_get_db
    test_client = TestClient(fastapi_app)
    try:
        yield test_client
    finally:
        fastapi_app.dependency_overrides.clear()
        alert_service.reset_providers()


# --- 1. Notification Provider Tests ---

def test_log_provider_delivery():
    """LogProvider records delivery without external network calls."""
    provider = LogProvider(channel="sms")
    result = provider.send("+1234567890", "Test alert message")
    assert result.success is True
    assert result.status == "sent"
    assert result.channel == "sms"
    assert result.provider_message_id.startswith("log-")
    assert result.error is None


def test_twilio_sms_provider_dry_run(monkeypatch):
    """TwilioSmsProvider in DRY_RUN mode logs and returns simulated delivery."""
    monkeypatch.setattr(settings, "NOTIFICATION_DRY_RUN", True)
    provider = TwilioSmsProvider()
    result = provider.send("+19876543210", "Dry run test alert")
    assert result.success is True
    assert result.status == "sent"
    assert "dry-run-sms-" in result.provider_message_id


def test_twilio_sms_provider_unconfigured(monkeypatch):
    """TwilioSmsProvider fails gracefully with error message if credentials missing."""
    monkeypatch.setattr(settings, "NOTIFICATION_DRY_RUN", False)
    monkeypatch.setattr(settings, "TWILIO_ACCOUNT_SID", None)
    monkeypatch.setattr(settings, "TWILIO_AUTH_TOKEN", None)
    provider = TwilioSmsProvider()
    result = provider.send("+19876543210", "Unconfigured test alert")
    assert result.success is False
    assert result.status == "failed"
    assert "not configured" in result.error


def test_whatsapp_provider_dry_run(monkeypatch):
    """WhatsAppProvider in DRY_RUN mode returns simulated delivery with formatted prefix."""
    monkeypatch.setattr(settings, "NOTIFICATION_DRY_RUN", True)
    provider = WhatsAppProvider()
    result = provider.send("+19876543210", "Dry run WhatsApp test")
    assert result.success is True
    assert result.status == "sent"
    assert "dry-run-wa-" in result.provider_message_id


# --- 2. Recipient CRUD & API Key Protection Tests ---

def test_recipient_crud_requires_api_key(client):
    """Recipient endpoints reject unauthorized requests with 401."""
    # GET without header
    res = client.get("/api/v1/recipients/")
    assert res.status_code == 401

    # POST with invalid key
    res = client.post(
        "/api/v1/recipients/",
        json={"name": "Attacker", "phone": "+1000000000", "channel": "sms", "role": "spy", "escalation_level": 1},
        headers={"X-API-Key": "wrong_key"}
    )
    assert res.status_code == 401


def test_recipient_crud_lifecycle(client):
    """Recipient full CRUD works properly when provided with valid X-API-Key."""
    headers = {"X-API-Key": settings.API_KEY}

    # 1. Create Recipient
    create_payload = {
        "name": "Ranger Davis",
        "phone": "+1999888777",
        "channel": "sms",
        "role": "field_responder",
        "escalation_level": 1,
        "active": True
    }
    create_res = client.post("/api/v1/recipients/", json=create_payload, headers=headers)
    assert create_res.status_code == 201
    created = create_res.json()
    assert created["id"] is not None
    assert created["name"] == "Ranger Davis"
    rec_id = created["id"]

    # 2. List Recipients
    list_res = client.get("/api/v1/recipients/", headers=headers)
    assert list_res.status_code == 200
    assert len(list_res.json()) >= 1

    # 3. Get Single Recipient
    get_res = client.get(f"/api/v1/recipients/{rec_id}", headers=headers)
    assert get_res.status_code == 200
    assert get_res.json()["phone"] == "+1999888777"

    # 4. Patch Recipient (escalate to level 2)
    patch_res = client.patch(
        f"/api/v1/recipients/{rec_id}",
        json={"escalation_level": 2, "role": "supervisor"},
        headers=headers
    )
    assert patch_res.status_code == 200
    assert patch_res.json()["escalation_level"] == 2

    # 5. Delete Recipient
    del_res = client.delete(f"/api/v1/recipients/{rec_id}", headers=headers)
    assert del_res.status_code == 200

    # 6. Verify Deleted
    get_again = client.get(f"/api/v1/recipients/{rec_id}", headers=headers)
    assert get_again.status_code == 404


# --- 3. Delivery Tracking & Fake Provider with Retries ---

class FlakyProvider(NotificationProvider):
    """Test provider that fails `fail_times` times before succeeding."""

    def __init__(self, fail_times: int = 1):
        self.fail_times = fail_times
        self.call_count = 0

    def send(self, recipient: str, message: str) -> DeliveryResult:
        self.call_count += 1
        if self.call_count <= self.fail_times:
            return DeliveryResult(success=False, status="failed", error="Transient network timeout", channel="sms")
        return DeliveryResult(success=True, status="sent", provider_message_id="flaky-success-id", channel="sms")


def test_delivery_retry_with_backoff(db_session, monkeypatch):
    """Alert service retries transient failures and updates NotificationLog."""
    monkeypatch.setattr(settings, "NOTIFICATION_MAX_RETRIES", 3)
    monkeypatch.setattr(settings, "NOTIFICATION_BACKOFF_FACTOR", 1.0)  # zero delay in tests

    flaky = FlakyProvider(fail_times=1)
    alert_service.set_provider("sms", flaky)

    # Seed an alert
    alert = Alert(
        node_id="node-retry-test",
        severity="CRITICAL",
        message="Fire anomaly detected",
        is_resolved=False,
        is_acknowledged=False,
        created_at=datetime.now(timezone.utc)
    )
    db_session.add(alert)
    db_session.commit()

    # Seed Level-1 recipient
    rec = Recipient(name="Patrol One", phone="+111222333", channel="sms", escalation_level=1, active=True)
    db_session.add(rec)
    db_session.commit()

    # Dispatch
    logs = alert_service.dispatch_alert_notifications(alert.id, db_session, target_level=1)
    assert len(logs) == 1

    # Expire session cache to read latest DB state committed by background delivery
    db_session.expire_all()
    refreshed_log = db_session.query(NotificationLog).filter(NotificationLog.id == logs[0].id).first()
    assert refreshed_log.status == "sent"
    assert refreshed_log.attempt == 2  # Succeeded on attempt 2
    assert refreshed_log.provider_message_id == "flaky-success-id"
    assert refreshed_log.error is None


# --- 4. Escalation & Acknowledgment Tests ---

def test_escalation_triggers_level_2_when_unacknowledged(db_session):
    """Unacknowledged alerts past ESCALATION_MINUTES trigger Level-2 notifications."""
    old_time = datetime.now(timezone.utc) - timedelta(minutes=20)

    # Create unacknowledged alert
    alert = Alert(
        node_id="node-esc-test",
        severity="CRITICAL",
        message="Unacknowledged fire condition",
        is_resolved=False,
        is_acknowledged=False,
        created_at=old_time
    )
    db_session.add(alert)

    # Level-1 Recipient (already notified in past)
    rec1 = Recipient(name="Ranger One", phone="+1111111111", channel="sms", escalation_level=1, active=True)
    # Level-2 Recipient (Supervisor)
    rec2 = Recipient(name="Chief Commander", phone="+1222222222", channel="sms", escalation_level=2, active=True)
    db_session.add_all([rec1, rec2])
    db_session.commit()

    # Simulate Level-1 notification log already dispatched
    log_l1 = NotificationLog(
        alert_id=alert.id,
        recipient="+1111111111",
        channel="sms",
        status="sent",
        escalation_level=1,
        created_at=old_time
    )
    db_session.add(log_l1)
    db_session.commit()

    # Run escalation scanner with 15 minute threshold
    escalated = alert_service.check_and_escalate_unacknowledged_alerts(db_session, escalation_minutes=15.0)

    assert alert.id in escalated

    # Verify Level-2 notification log was created
    l2_logs = db_session.query(NotificationLog).filter(
        NotificationLog.alert_id == alert.id,
        NotificationLog.escalation_level == 2
    ).all()
    assert len(l2_logs) == 1
    assert "Chief Commander" in l2_logs[0].recipient
    assert l2_logs[0].status == "sent"


def test_acknowledged_alert_does_not_escalate(db_session):
    """Acknowledged alerts are suppressed from Level-2 escalation."""
    old_time = datetime.now(timezone.utc) - timedelta(minutes=25)

    alert = Alert(
        node_id="node-ack-test",
        severity="CRITICAL",
        message="Acknowledged fire incident",
        is_resolved=False,
        is_acknowledged=True,  # Acknowledged by ranger
        acknowledged_at=old_time + timedelta(minutes=2),
        acknowledged_by="Ranger Dave",
        created_at=old_time
    )
    db_session.add(alert)
    db_session.commit()

    escalated = alert_service.check_and_escalate_unacknowledged_alerts(db_session, escalation_minutes=15.0)
    assert alert.id not in escalated


def test_acknowledge_endpoint(client, db_session):
    """POST /alerts/{id}/acknowledge sets acknowledgement fields and halts escalation."""
    alert = Alert(
        node_id="node-api-ack",
        severity="CRITICAL",
        message="Smoke anomaly needing confirmation",
        is_resolved=False,
        is_acknowledged=False,
        created_at=datetime.now(timezone.utc)
    )
    db_session.add(alert)
    db_session.commit()
    db_session.refresh(alert)

    # Call acknowledge endpoint
    res = client.post(
        f"/api/v1/alerts/{alert.id}/acknowledge",
        json={"acknowledged_by": "Chief Warden"},
        headers={"X-API-Key": settings.API_KEY}
    )
    assert res.status_code == 200
    data = res.json()
    assert data["is_acknowledged"] is True
    assert data["acknowledged_by"] == "Chief Warden"
    assert data["acknowledged_at"] is not None

    # Verify in DB
    refreshed = db_session.query(Alert).filter(Alert.id == alert.id).first()
    assert refreshed.is_acknowledged is True
    assert refreshed.acknowledged_by == "Chief Warden"
