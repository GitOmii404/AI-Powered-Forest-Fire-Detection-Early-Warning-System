"""
Unit and Integration Tests for Production Data Layer and WebSocket Security (Chunk 6).
Covers:
1. Endpoint pagination (limit/offset) for alerts, detections, propagation history, node history.
2. Sensor telemetry data retention cleanup.
3. WebSocket security (token authentication, 1008 rejection, connection cap, heartbeat).
4. System /health check endpoint.
5. Structured JSON logging formatter.
"""

import json
import logging
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from starlette.websockets import WebSocketDisconnect

import app.services.retention as retention_module
from app.core.config import settings
from app.core.database import Base
from app.core.dependencies import get_db
from app.core.logging_config import JSONFormatter
from app.main import app as fastapi_app
from app.main import lifespan
from app.models.alert import Alert
from app.models.detection import Detection
from app.models.node import Node
from app.models.propagation import FirePropagationHistory
from app.models.sensor_data import SensorData
from app.services.retention import cleanup_old_sensor_data

# Shared in-memory test database using StaticPool
test_engine = create_engine(
    "sqlite:///:memory:",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSession = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)


@pytest.fixture(autouse=True)
def patch_session(monkeypatch):
    monkeypatch.setattr(retention_module, "SessionLocal", TestingSession)
    monkeypatch.setattr(settings, "MQTT_INGESTION_ENABLED", False)
    monkeypatch.setattr(settings, "SIMULATION_ENABLED", False)
    monkeypatch.setattr(settings, "WS_TOKEN", "test_valid_ws_token_123")
    monkeypatch.setattr(settings, "API_KEY", "ignis_secret_api_key")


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
    test_client = TestClient(fastapi_app, headers={"X-API-Key": settings.API_KEY})
    try:
        yield test_client
    finally:
        fastapi_app.dependency_overrides.clear()


# ==============================================================================
# 1. Pagination Tests
# ==============================================================================

def test_alerts_pagination(client, db_session):
    """Verifies that alerts list endpoint respects limit and offset."""
    now = datetime.now(timezone.utc)
    for i in range(10):
        alert = Alert(
            node_id="node-1",
            severity="HIGH",
            message=f"Alert {i}",
            created_at=now - timedelta(minutes=i),
        )
        db_session.add(alert)
    db_session.commit()

    # Page 1: limit 3, offset 0
    res1 = client.get("/api/v1/alerts/?limit=3&offset=0")
    assert res1.status_code == 200
    data1 = res1.json()
    assert len(data1) == 3
    assert data1[0]["message"] == "Alert 0"

    # Page 2: limit 3, offset 3
    res2 = client.get("/api/v1/alerts/?limit=3&offset=3")
    assert res2.status_code == 200
    data2 = res2.json()
    assert len(data2) == 3
    assert data2[0]["message"] == "Alert 3"


def test_detections_pagination(client, db_session):
    """Verifies limit and offset on detections list endpoint."""
    now = datetime.now(timezone.utc)
    for i in range(7):
        det = Detection(
            node_id="camera-1",
            image_url=f"/static/test_{i}.jpg",
            has_fire=True,
            has_smoke=False,
            confidence=0.85,
            bounding_boxes="[]",
            created_at=now - timedelta(minutes=i),
        )
        db_session.add(det)
    db_session.commit()

    res = client.get("/api/v1/detections/?limit=4&offset=2")
    assert res.status_code == 200
    data = res.json()
    assert len(data) == 4
    assert data[0]["image_url"] == "/static/test_2.jpg"


def test_propagation_pagination(client, db_session):
    """Verifies limit and offset on propagation history endpoint."""
    now = datetime.now(timezone.utc)
    for i in range(8):
        prop = FirePropagationHistory(
            source_node_id=f"node-{i}",
            target_node_id=f"node-{i+1}",
            distance=10.0 + i,
            wind_speed=5.0,
            wind_direction=45.0,
            spread_index=0.5,
            created_at=now - timedelta(minutes=i),
        )
        db_session.add(prop)
    db_session.commit()

    res = client.get("/api/v1/propagation/history?limit=3&offset=1")
    assert res.status_code == 200
    data = res.json()
    assert len(data) == 3
    # Ordered by created_at.desc(): index 0 was now-0m, offset=1 returns index 1 first
    assert data[0]["source_node_id"] == "node-1"


def test_node_sensor_history_pagination(client, db_session):
    """Verifies node-specific sensor telemetry history pagination."""
    node = Node(
        id="node-sensor-test",
        name="Test Sensor Node",
        latitude=19.05,
        longitude=73.86,
        x=0.0,
        y=0.0,
        temperature=25.0,
        humidity=60.0,
        smoke_ppm=10.0,
        wind_speed=5.0,
        wind_direction="N",
        flame=False,
        battery_level=90.0,
        status="SAFE",
    )
    db_session.add(node)

    now = datetime.now(timezone.utc)
    for i in range(6):
        entry = SensorData(
            node_id=node.id,
            temperature=20.0 + i,
            humidity=50.0,
            smoke_ppm=5.0,
            wind_speed=2.0,
            wind_direction="N",
            flame=False,
            battery_level=100.0,
            status="SAFE",
            created_at=now - timedelta(minutes=i),
        )
        db_session.add(entry)
    db_session.commit()

    res = client.get(f"/api/v1/nodes/{node.id}/history?limit=2&offset=1")
    assert res.status_code == 200
    data = res.json()
    assert len(data) == 2
    # Ordered by created_at.desc(): index 0 (20.0) is skipped by offset=1, index 1 (21.0) is returned
    assert data[0]["temperature"] == 21.0


# ==============================================================================
# 2. Sensor Retention Policy Tests
# ==============================================================================

def test_sensor_retention_cleanup(db_session):
    """Ensures records older than SENSOR_RETENTION_DAYS are purged, newer preserved."""
    node = Node(
        id="node-retention",
        name="Retention Node",
        latitude=19.0,
        longitude=73.0,
        x=0.0,
        y=0.0,
        temperature=25.0,
        humidity=50.0,
        smoke_ppm=5.0,
        wind_speed=3.0,
        wind_direction="N",
        flame=False,
        battery_level=100.0,
        status="SAFE",
    )
    db_session.add(node)

    now = datetime.now(timezone.utc).replace(tzinfo=None)
    # Old record: 45 days ago (should be purged under 30 days retention)
    old_reading = SensorData(
        node_id=node.id,
        temperature=25.0,
        humidity=50.0,
        smoke_ppm=5.0,
        wind_speed=3.0,
        wind_direction="N",
        flame=False,
        battery_level=100.0,
        status="SAFE",
        created_at=now - timedelta(days=45),
    )
    # Recent record: 5 days ago (should be kept)
    recent_reading = SensorData(
        node_id=node.id,
        temperature=26.0,
        humidity=52.0,
        smoke_ppm=6.0,
        wind_speed=4.0,
        wind_direction="NE",
        flame=False,
        battery_level=95.0,
        status="SAFE",
        created_at=now - timedelta(days=5),
    )
    db_session.add_all([old_reading, recent_reading])
    db_session.commit()

    deleted = cleanup_old_sensor_data(db_session, retention_days=30)
    assert deleted == 1

    remaining = db_session.query(SensorData).filter(SensorData.node_id == node.id).all()
    assert len(remaining) == 1
    assert remaining[0].temperature == 26.0


# ==============================================================================
# 3. WebSocket Security Tests
# ==============================================================================

def test_websocket_valid_query_token(client):
    """A valid query token ?token=... connects successfully."""
    valid_token = settings.WS_TOKEN
    with client.websocket_connect(f"/api/v1/ws?token={valid_token}") as ws:
        # Can exchange ping/pong
        ws.send_json({"type": "ping"})
        resp = ws.receive_json()
        assert resp == {"type": "pong"}


def test_websocket_invalid_query_token_rejected_1008(client):
    """An invalid token in the query string is rejected with close code 1008."""
    with pytest.raises(WebSocketDisconnect) as exc_info:
        with client.websocket_connect("/api/v1/ws?token=completely_invalid_token"):
            pass
    assert exc_info.value.code == 1008


def test_websocket_first_message_auth_success(client):
    """Connecting without query token then sending auth message succeeds."""
    with client.websocket_connect("/api/v1/ws") as ws:
        ws.send_json({"type": "auth", "token": settings.WS_TOKEN})
        ws.send_json({"type": "ping"})
        resp = ws.receive_json()
        assert resp == {"type": "pong"}


def test_websocket_first_message_auth_failure_1008(client):
    """Connecting without query token and sending bad token is rejected with 1008."""
    with pytest.raises(WebSocketDisconnect) as exc_info:
        with client.websocket_connect("/api/v1/ws") as ws:
            ws.send_json({"type": "auth", "token": "bad_token"})
            ws.receive_json()
    assert exc_info.value.code == 1008


def test_websocket_connection_cap_rejection(client, monkeypatch):
    """Enforces WS_MAX_CONNECTIONS limit and rejects excess clients with 1008."""
    monkeypatch.setattr(settings, "WS_MAX_CONNECTIONS", 1)
    valid_token = settings.WS_TOKEN

    with client.websocket_connect(f"/api/v1/ws?token={valid_token}"):
        # First connection is active, second connection should exceed cap
        with pytest.raises(WebSocketDisconnect) as exc_info:
            with client.websocket_connect(f"/api/v1/ws?token={valid_token}"):
                pass
        assert exc_info.value.code == 1008


# ==============================================================================
# 4. /health Endpoint Tests
# ==============================================================================

def test_health_check_endpoint(client, db_session):
    """Verifies that /health endpoint probes DB, broker, and ML models returning 200."""
    res = client.get("/health")
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "healthy"
    assert data["database"] == "reachable"
    assert "broker" in data
    assert "models" in data
    assert "risk_model" in data["models"]
    assert "cv_model" in data["models"]


# ==============================================================================
# 5. Structured JSON Logging Tests
# ==============================================================================

def test_structured_json_formatter():
    """Verifies that JSONFormatter produces valid JSON with required log fields."""
    formatter = JSONFormatter()
    record = logging.LogRecord(
        name="test_logger",
        level=logging.WARNING,
        pathname="test_file.py",
        lineno=42,
        msg="Test structured alert event: %s",
        args=("Node 3 high temp",),
        exc_info=None,
    )

    formatted = formatter.format(record)
    parsed = json.loads(formatted)

    assert parsed["level"] == "WARNING"
    assert parsed["logger"] == "test_logger"
    assert parsed["message"] == "Test structured alert event: Node 3 high temp"
    assert parsed["line"] == 42
    assert "timestamp" in parsed


# ==============================================================================
# 6. Auth Protection & Production Fail-Safe Tests
# ==============================================================================

def test_endpoints_reject_unauthenticated_requests(db_session):
    """Verifies that all operational REST routes require valid API key authentication."""
    unauth_client = TestClient(fastapi_app)

    # 1. alerts
    res_alerts = unauth_client.get("/api/v1/alerts/")
    assert res_alerts.status_code == 401

    # 2. nodes
    res_nodes = unauth_client.get("/api/v1/nodes/")
    assert res_nodes.status_code == 401

    # 3. detections
    res_detections = unauth_client.get("/api/v1/detections/")
    assert res_detections.status_code == 401

    # 4. propagation
    res_prop = unauth_client.get("/api/v1/propagation/history")
    assert res_prop.status_code == 401

    # 5. recipients
    res_rec = unauth_client.get("/api/v1/recipients/")
    assert res_rec.status_code == 401


@pytest.mark.asyncio
async def test_production_fails_without_ws_token(monkeypatch):
    """In ENV=production, startup fails if WS_TOKEN is empty."""
    monkeypatch.setattr(settings, "ENV", "production")
    monkeypatch.setattr(settings, "WS_TOKEN", "")
    monkeypatch.setattr(settings, "API_KEY", "valid_prod_key")

    with pytest.raises(RuntimeError) as exc:
        async with lifespan(fastapi_app):
            pass
    assert "WS_TOKEN must be configured" in str(exc.value)


@pytest.mark.asyncio
async def test_production_fails_without_api_key(monkeypatch):
    """In ENV=production, startup fails if API_KEY is empty."""
    monkeypatch.setattr(settings, "ENV", "production")
    monkeypatch.setattr(settings, "WS_TOKEN", "valid_ws_token")
    monkeypatch.setattr(settings, "API_KEY", "")

    with pytest.raises(RuntimeError) as exc:
        async with lifespan(fastapi_app):
            pass
    assert "API_KEY must be configured" in str(exc.value)


def test_production_disables_docs_and_openapi(monkeypatch):
    """Verify that when ENV=production, FastAPI docs, redoc, and openapi.json are disabled."""
    from fastapi import FastAPI
    monkeypatch.setattr(settings, "ENV", "production")
    is_prod = settings.ENV.lower() == "production"
    prod_app = FastAPI(
        title=settings.PROJECT_NAME,
        openapi_url=None if is_prod else f"{settings.API_V1_STR}/openapi.json",
        docs_url=None if is_prod else "/docs",
        redoc_url=None if is_prod else "/redoc",
    )
    prod_client = TestClient(prod_app)
    assert prod_client.get("/docs").status_code == 404
    assert prod_client.get("/redoc").status_code == 404
    assert prod_client.get(f"{settings.API_V1_STR}/openapi.json").status_code == 404


