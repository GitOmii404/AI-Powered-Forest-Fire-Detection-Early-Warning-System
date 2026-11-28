"""
Tests for Sensor Ingestion Service, Payload Validation, and Offline Heartbeat Monitoring.
"""

from datetime import datetime, timedelta, timezone

import pytest
from pydantic import ValidationError
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.database import Base
from app.models.alert import Alert
from app.models.detection import Detection  # noqa: F401
from app.models.node import Node
from app.models.propagation import FirePropagationHistory  # noqa: F401
from app.models.sensor_data import SensorData
from app.services.ingestion import (
    NodeTelemetryPayload,
    check_heartbeat_timeouts,
    process_telemetry_payload,
)


@pytest.fixture
def test_db():
    engine = create_engine("sqlite:///:memory:")
    TestingSession = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)
    db = TestingSession()
    try:
        yield db
    finally:
        db.close()


def test_payload_validation_success():
    """Valid payload fields pass validation cleanly."""
    valid_data = {
        "temperature": 27.5,
        "humidity": 45.0,
        "smoke_ppm": 20.0,
        "wind_speed": 10.5,
        "wind_direction": "NE",
        "flame": False,
        "battery": 92.0,
        "ts": "2026-10-29T12:00:00Z",
        "latitude": 19.0520,
        "longitude": 73.8610
    }
    payload = NodeTelemetryPayload(**valid_data)
    assert payload.temperature == 27.5
    assert payload.wind_direction == "NE"
    assert payload.battery == 92.0


def test_payload_battery_level_alias():
    """Payload handles 'battery_level' as alias for 'battery'."""
    data = {
        "temperature": 25.0,
        "humidity": 50.0,
        "smoke_ppm": 10.0,
        "wind_speed": 5.0,
        "wind_direction": "S",
        "flame": False,
        "battery_level": 88.0,
        "ts": 1700000000
    }
    payload = NodeTelemetryPayload(**data)
    assert payload.battery == 88.0


@pytest.mark.parametrize("invalid_field,invalid_value", [
    ("humidity", 125.0),       # humidity > 100
    ("humidity", -5.0),        # humidity < 0
    ("temperature", 150.0),    # temp > 120
    ("temperature", -60.0),    # temp < -50
    ("smoke_ppm", -10.0),      # smoke < 0
    ("smoke_ppm", 20000.0),    # smoke > 10000
    ("wind_speed", -1.0),      # speed < 0
    ("wind_direction", "UP"),  # invalid direction
    ("battery", 110.0),        # battery > 100
])
def test_payload_validation_rejects_out_of_bounds(invalid_field, invalid_value):
    """Payload validator raises ValidationError on out-of-range values."""
    base_data = {
        "temperature": 25.0,
        "humidity": 50.0,
        "smoke_ppm": 10.0,
        "wind_speed": 5.0,
        "wind_direction": "N",
        "flame": False,
        "battery": 90.0,
        "ts": 12345
    }
    base_data[invalid_field] = invalid_value
    with pytest.raises(ValidationError):
        NodeTelemetryPayload(**base_data)


def test_process_telemetry_safe_reading(test_db):
    """Safe telemetry upserts node and inserts SensorData without critical alerts."""
    payload = {
        "temperature": 22.0,
        "humidity": 55.0,
        "smoke_ppm": 12.0,
        "wind_speed": 6.0,
        "wind_direction": "NW",
        "flame": False,
        "battery": 98.0,
        "ts": "2026-10-29T12:00:00Z",
        "latitude": 19.055,
        "longitude": 73.865
    }

    node = process_telemetry_payload("node-test-1", payload, test_db)
    assert node.id == "node-test-1"
    assert node.status == "SAFE"
    assert node.latitude == 19.055
    assert node.longitude == 73.865

    # Verify SensorData row inserted
    sensor_rows = test_db.query(SensorData).filter(SensorData.node_id == "node-test-1").all()
    assert len(sensor_rows) == 1
    assert sensor_rows[0].temperature == 22.0

    # Verify no critical alerts triggered
    alerts = test_db.query(Alert).filter(Alert.node_id == "node-test-1").all()
    assert len(alerts) == 0


def test_process_telemetry_extreme_fire_reading(test_db):
    """Extreme telemetry updates node status to FIRE and triggers an alert."""
    payload = {
        "temperature": 78.0,
        "humidity": 12.0,
        "smoke_ppm": 450.0,
        "wind_speed": 35.0,
        "wind_direction": "E",
        "flame": True,
        "battery": 80.0,
        "ts": "2026-10-29T12:05:00Z"
    }

    node = process_telemetry_payload("node-fire-1", payload, test_db)
    assert node.status == "FIRE"
    assert node.flame is True

    # Alert should have been triggered
    alerts = test_db.query(Alert).filter(Alert.node_id == "node-fire-1").all()
    assert len(alerts) >= 1
    assert alerts[0].severity in ["HIGH", "CRITICAL"]


def test_check_heartbeat_timeouts(test_db):
    """Nodes with stale last_active are marked OFFLINE and generate LOW severity alerts."""
    now = datetime.now(timezone.utc)
    fresh_time = now - timedelta(seconds=10)
    stale_time = now - timedelta(seconds=120)

    # Node 1: fresh active
    n1 = Node(
        id="node-active",
        name="Active Node",
        latitude=19.05,
        longitude=73.86,
        status="SAFE",
        last_active=fresh_time,
        temperature=25.0,
        humidity=50.0,
        smoke_ppm=10.0,
        wind_speed=5.0,
        wind_direction="N",
        flame=False
    )
    # Node 2: timed out
    n2 = Node(
        id="node-stale",
        name="Stale Node",
        latitude=19.06,
        longitude=73.87,
        status="SAFE",
        last_active=stale_time,
        temperature=24.0,
        humidity=52.0,
        smoke_ppm=11.0,
        wind_speed=4.0,
        wind_direction="NE",
        flame=False
    )
    # Node 3: already offline
    n3 = Node(
        id="node-already-off",
        name="Offline Node",
        latitude=19.07,
        longitude=73.88,
        status="OFFLINE",
        last_active=stale_time,
        temperature=0.0,
        humidity=0.0,
        smoke_ppm=0.0,
        wind_speed=0.0,
        wind_direction="N",
        flame=False
    )

    test_db.add_all([n1, n2, n3])
    test_db.commit()

    # Run timeout check with 60 second timeout threshold
    timed_out = check_heartbeat_timeouts(test_db, timeout_seconds=60.0)

    assert "node-stale" in timed_out
    assert "node-active" not in timed_out
    assert "node-already-off" not in timed_out

    # Verify status changed in DB
    updated_n2 = test_db.query(Node).filter(Node.id == "node-stale").first()
    assert updated_n2.status == "OFFLINE"

    # Verify LOW severity alert logged for node-stale
    stale_alerts = test_db.query(Alert).filter(Alert.node_id == "node-stale").all()
    assert len(stale_alerts) == 1
    assert stale_alerts[0].severity == "LOW"
    assert "heartbeat lost" in stale_alerts[0].message
