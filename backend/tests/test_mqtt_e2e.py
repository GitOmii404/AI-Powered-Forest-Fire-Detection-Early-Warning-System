"""
End-to-End Integration Test for MQTT Telemetry Ingestion, Risk Pipeline,
Database Persistence, Alert Generation, and WebSocket Event Broadcast.
"""

import asyncio
import json
import socket
import time
from datetime import UTC, datetime
from typing import List

import paho.mqtt.client as mqtt
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from starlette.websockets import WebSocketState

import app.services.ingestion as ingestion_module
from app.core.config import settings
from app.core.database import Base
from app.models.alert import Alert
from app.models.sensor_data import SensorData
from app.services.ingestion import ingestion_service, process_telemetry_payload
from app.services.websocket_manager import manager as ws_manager


def is_broker_accessible(host: str, port: int, timeout: float = 1.0) -> bool:
    """Checks if a real TCP MQTT broker is reachable."""
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except (OSError, ConnectionRefusedError):
        return False


class DummyWebSocket:
    """Mock WebSocket client to capture broadcast events from ws_manager."""
    def __init__(self):
        self.client_state = WebSocketState.CONNECTED
        self.messages: List[dict] = []

    async def accept(self):
        pass

    async def send_json(self, data: dict):
        self.messages.append(data)

    async def send_text(self, data: str):
        self.messages.append(json.loads(data))


@pytest.fixture
def e2e_db(monkeypatch):
    """Isolated in-memory database for E2E verification."""
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSession = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)

    monkeypatch.setattr(ingestion_module, "SessionLocal", TestingSession)
    monkeypatch.setattr("app.services.alert_service.SessionLocal", TestingSession)

    session = TestingSession()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)


@pytest.mark.asyncio
async def test_telemetry_ingestion_e2e_pipeline(e2e_db, monkeypatch):
    """
    Asserts complete flow:
    Payload -> Ingestion Validation -> Upsert Node -> Insert SensorData
    -> Fuzzy/Prevention Engine -> High Severity Alert -> WebSocket Broadcast.
    """
    dummy_ws = DummyWebSocket()
    await ws_manager.connect(dummy_ws)

    test_node_id = "node-e2e-test"
    high_fire_payload = {
        "temperature": 52.0,
        "humidity": 14.0,
        "smoke_ppm": 210.0,
        "wind_speed": 22.0,
        "wind_direction": "NE",
        "flame": True,
        "battery": 88.0,
        "ts": datetime.now(UTC).isoformat(),
        "latitude": 19.1234,
        "longitude": 73.5678
    }

    loop = asyncio.get_running_loop()

    # Process reading through ingestion pipeline
    node = process_telemetry_payload(
        node_id=test_node_id,
        payload_data=high_fire_payload,
        db=e2e_db,
        main_loop=loop
    )

    # Allow async tasks on loop to deliver WebSocket broadcast
    await asyncio.sleep(0.05)

    # 1. Assert Node state
    assert node.status == "FIRE"
    assert node.temperature == 52.0
    assert node.flame is True

    # 2. Assert SensorData row persisted
    sensor_entry = e2e_db.query(SensorData).filter(SensorData.node_id == test_node_id).first()
    assert sensor_entry is not None
    assert sensor_entry.temperature == 52.0
    assert sensor_entry.smoke_ppm == 210.0
    assert sensor_entry.status == "FIRE"

    # 3. Assert Alert raised
    alert = e2e_db.query(Alert).filter(Alert.node_id == test_node_id).first()
    assert alert is not None
    assert alert.severity in ["HIGH", "CRITICAL"]
    assert alert.is_resolved is False

    # 4. Assert WebSocket broadcast events received
    assert len(dummy_ws.messages) > 0
    message_types = [m.get("type") for m in dummy_ws.messages]
    assert "telemetry_update" in message_types or "alert" in message_types

    ws_manager.disconnect(dummy_ws)


@pytest.mark.asyncio
async def test_real_mqtt_broker_network_e2e(e2e_db, monkeypatch):
    """
    End-to-End integration test across real network socket:
    Publishes telemetry over real MQTT broker and verifies DB rows, alerts, and WS broadcast.
    Automatically runs when broker is reachable (e.g. in CI or Docker Compose).
    """
    broker_host = settings.MQTT_BROKER_HOST
    broker_port = settings.MQTT_BROKER_PORT

    if not is_broker_accessible(broker_host, broker_port):
        pytest.skip(f"MQTT Broker at {broker_host}:{broker_port} is not accessible. Skipping live network E2E test.")

    loop = asyncio.get_running_loop()
    dummy_ws = DummyWebSocket()
    await ws_manager.connect(dummy_ws)

    # Start ingestion service with the active event loop
    ingestion_service.start(main_loop=loop)
    time.sleep(0.5)

    # Use publisher client to publish reading
    pub_client = mqtt.Client(
        mqtt.CallbackAPIVersion.VERSION2,
        client_id=f"test_e2e_publisher_{int(time.time())}"
    )
    if settings.MQTT_USER and settings.MQTT_PASSWORD:
        pub_client.username_pw_set(settings.MQTT_USER, settings.MQTT_PASSWORD)

    pub_client.connect(broker_host, broker_port, keepalive=30)
    pub_client.loop_start()

    real_node_id = "node-live-mqtt-e2e"
    topic = f"ignis/nodes/{real_node_id}/telemetry"
    payload = {
        "temperature": 55.0,
        "humidity": 12.0,
        "smoke_ppm": 250.0,
        "wind_speed": 18.0,
        "wind_direction": "SW",
        "flame": True,
        "battery": 92.0,
        "ts": datetime.now(UTC).isoformat(),
        "latitude": 19.0400,
        "longitude": 73.8100
    }

    res = pub_client.publish(topic, json.dumps(payload).encode("utf-8"), qos=1)
    res.wait_for_publish(timeout=3.0)

    # Wait up to 3 seconds for message delivery & consumption
    row = None
    for _ in range(30):
        await asyncio.sleep(0.1)
        row = e2e_db.query(SensorData).filter(SensorData.node_id == real_node_id).first()
        if row is not None:
            break

    pub_client.loop_stop()
    pub_client.disconnect()
    ingestion_service.stop()
    ws_manager.disconnect(dummy_ws)

    assert row is not None, "Failed to ingest SensorData row over live MQTT broker"
    assert row.temperature == 55.0

    alert = e2e_db.query(Alert).filter(Alert.node_id == real_node_id).first()
    assert alert is not None
    assert alert.severity in ["HIGH", "CRITICAL"]
