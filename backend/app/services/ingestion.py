import asyncio
import json
import logging
from datetime import datetime, timezone
from typing import Any, Optional, Union

import paho.mqtt.client as mqtt
from pydantic import BaseModel, Field, field_validator, model_validator
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import SessionLocal
from app.models.node import Node
from app.models.sensor_data import SensorData
from app.services.alert_service import alert_service
from app.services.fuzzy_engine import evaluate_fuzzy_risk
from app.services.prevention import evaluate_fire_risk
from app.services.websocket_manager import manager as ws_manager

logger = logging.getLogger(__name__)

VALID_WIND_DIRECTIONS = {"N", "NNE", "NE", "ENE", "E", "ESE", "SE", "SSE",
                         "S", "SSW", "SW", "WSW", "W", "WNW", "NW", "NNW"}


class NodeTelemetryPayload(BaseModel):
    temperature: float = Field(..., ge=-50.0, le=120.0, description="Temperature in Celsius (-50 to 120)")
    humidity: float = Field(..., ge=0.0, le=100.0, description="Relative Humidity percentage (0 to 100)")
    smoke_ppm: float = Field(..., ge=0.0, le=10000.0, description="Smoke/gas sensor reading (0 to 10000)")
    wind_speed: float = Field(..., ge=0.0, le=250.0, description="Wind speed in km/h (0 to 250)")
    wind_direction: str = Field(..., description="Wind direction (e.g. N, NE, E, SE, S, SW, W, NW)")
    flame: bool = Field(..., description="Flame sensor binary trigger")
    battery: float = Field(..., ge=0.0, le=100.0, description="Battery level percentage (0 to 100)")
    ts: Union[float, int, str, datetime] = Field(..., description="Timestamp of telemetry reading")
    latitude: Optional[float] = Field(None, ge=-90.0, le=90.0, description="Optional node latitude")
    longitude: Optional[float] = Field(None, ge=-180.0, le=180.0, description="Optional node longitude")

    @model_validator(mode="before")
    @classmethod
    def normalize_battery(cls, data: Any) -> Any:
        if isinstance(data, dict):
            if "battery" not in data and "battery_level" in data:
                data["battery"] = data["battery_level"]
        return data

    @field_validator("wind_direction")
    @classmethod
    def validate_wind_direction(cls, v: str) -> str:
        cleaned = v.strip().upper()
        if cleaned not in VALID_WIND_DIRECTIONS:
            raise ValueError(
                f"Invalid wind_direction '{v}'. Expected one of {sorted(VALID_WIND_DIRECTIONS)}"
            )
        return cleaned


def process_telemetry_payload(
    node_id: str,
    payload_data: Union[dict, NodeTelemetryPayload],
    db: Session,
    main_loop: Optional[asyncio.AbstractEventLoop] = None
) -> Node:
    """
    Validates telemetry payload, upserts Node record, creates SensorData log,
    evaluates prevention + fuzzy risk pipeline, updates node status,
    and raises alerts on elevated risk levels.
    """
    if isinstance(payload_data, dict):
        validated = NodeTelemetryPayload(**payload_data)
    else:
        validated = payload_data

    now_utc = datetime.now(timezone.utc)

    # 1. Upsert Node record
    node = db.query(Node).filter(Node.id == node_id).first()
    if not node:
        logger.info(f"[INGESTION] Discovered new node {node_id} via telemetry.")
        node = Node(
            id=node_id,
            name=f"Node {node_id}",
            latitude=validated.latitude if validated.latitude is not None else 19.0520,
            longitude=validated.longitude if validated.longitude is not None else 73.8610,
            x=0.0,
            y=0.0,
            temperature=round(validated.temperature, 2),
            humidity=round(validated.humidity, 2),
            smoke_ppm=round(validated.smoke_ppm, 2),
            wind_speed=round(validated.wind_speed, 2),
            wind_direction=validated.wind_direction,
            flame=validated.flame,
            battery_level=round(validated.battery, 2),
            status="SAFE",
            last_active=now_utc
        )
        db.add(node)
    else:
        if validated.latitude is not None:
            node.latitude = validated.latitude
        if validated.longitude is not None:
            node.longitude = validated.longitude
        node.temperature = round(validated.temperature, 2)
        node.humidity = round(validated.humidity, 2)
        node.smoke_ppm = round(validated.smoke_ppm, 2)
        node.wind_speed = round(validated.wind_speed, 2)
        node.wind_direction = validated.wind_direction
        node.flame = validated.flame
        node.battery_level = round(validated.battery, 2)
        node.last_active = now_utc

    # 2. Pipeline: Prevention Rule / ML Risk + Fuzzy Engine
    prevention_status = evaluate_fire_risk(
        node.temperature,
        node.humidity,
        node.smoke_ppm,
        node.wind_speed,
        node.flame
    )

    fuzzy_risk, fuzzy_conf = evaluate_fuzzy_risk(
        node.temperature,
        node.humidity,
        node.smoke_ppm,
        node.wind_speed
    )

    # 3. Determine Node Status
    if node.flame or fuzzy_risk == "Extreme" or prevention_status == "FIRE":
        node.status = "FIRE"
    elif (
        fuzzy_risk == "High"
        or prevention_status == "WARNING"
        or node.smoke_ppm > 80.0
        or node.temperature > 48.0
    ):
        node.status = "WARNING"
    else:
        node.status = "SAFE"

    # 4. Insert SensorData row
    sensor_log = SensorData(
        node_id=node.id,
        temperature=node.temperature,
        humidity=node.humidity,
        smoke_ppm=node.smoke_ppm,
        wind_speed=node.wind_speed,
        wind_direction=node.wind_direction,
        flame=node.flame,
        battery_level=node.battery_level,
        status=node.status
    )
    db.add(sensor_log)
    db.commit()
    db.refresh(node)

    # 5. Alert Trigger on elevated Fuzzy Risk
    if fuzzy_risk in ["High", "Extreme"]:
        severity_map = "CRITICAL" if fuzzy_risk == "Extreme" else "HIGH"
        alert_service.trigger_alert(
            db=db,
            node_id=node.id,
            severity=severity_map,
            message=(
                f"{fuzzy_risk.upper()} risk calculated by Fuzzy Risk Engine "
                f"(Confidence: {fuzzy_conf:.2f})."
            ),
            coordinates=(
                node.latitude if node.latitude is not None else node.x,
                node.longitude if node.longitude is not None else node.y
            ),
            temperature=node.temperature
        )

    # 6. Broadcast telemetry over WebSockets
    telemetry_packet = {
        "type": "telemetry_update",
        "nodes": [{
            "id": node.id,
            "name": node.name,
            "x": node.x,
            "y": node.y,
            "latitude": node.latitude,
            "longitude": node.longitude,
            "temperature": node.temperature,
            "humidity": node.humidity,
            "smoke_ppm": node.smoke_ppm,
            "wind_speed": node.wind_speed,
            "wind_direction": node.wind_direction,
            "flame": node.flame,
            "battery_level": node.battery_level,
            "status": node.status,
            "fuzzy_risk": fuzzy_risk,
            "fuzzy_confidence": round(fuzzy_conf, 2),
            "last_active": node.last_active.isoformat() if node.last_active else None
        }]
    }

    _safe_broadcast(telemetry_packet, main_loop)
    return node


def check_heartbeat_timeouts(
    db: Session,
    timeout_seconds: Optional[float] = None,
    main_loop: Optional[asyncio.AbstractEventLoop] = None
) -> list[str]:
    """
    Checks all nodes. If a node has received no telemetry within timeout_seconds,
    marks its status as OFFLINE and raises a low-severity alert.
    Returns list of newly OFFLINE node IDs.
    """
    if timeout_seconds is None:
        timeout_seconds = settings.NODE_HEARTBEAT_TIMEOUT

    now_utc = datetime.now(timezone.utc)
    nodes = db.query(Node).all()
    timed_out_ids = []

    for node in nodes:
        if node.status == "OFFLINE":
            continue

        last_seen = node.last_active
        if last_seen and last_seen.tzinfo is None:
            last_seen = last_seen.replace(tzinfo=timezone.utc)

        elapsed = (now_utc - last_seen).total_seconds() if last_seen else float("inf")

        if elapsed > timeout_seconds:
            logger.warning(
                f"[INGESTION] Node {node.id} heartbeat timed out ({elapsed:.1f}s > {timeout_seconds}s). "
                f"Marking OFFLINE."
            )
            node.status = "OFFLINE"
            timed_out_ids.append(node.id)

            alert_service.trigger_alert(
                db=db,
                node_id=node.id,
                severity="LOW",
                message=(
                    f"Node {node.id} heartbeat lost. No message received for "
                    f"{elapsed:.1f}s (threshold: {timeout_seconds:.1f}s). Marked OFFLINE."
                ),
                coordinates=(
                    node.latitude if node.latitude is not None else node.x,
                    node.longitude if node.longitude is not None else node.y
                ),
                temperature=node.temperature or 0.0
            )

    if timed_out_ids:
        db.commit()
        # Broadcast offline status
        offline_update = {
            "type": "node_status_update",
            "nodes": [{"id": nid, "status": "OFFLINE"} for nid in timed_out_ids]
        }
        _safe_broadcast(offline_update, main_loop)

    return timed_out_ids


def _safe_broadcast(packet: dict, loop: Optional[asyncio.AbstractEventLoop] = None):
    """Safely dispatches async WebSocket broadcast from sync or async contexts."""
    target_loop = loop
    if target_loop is None:
        try:
            target_loop = asyncio.get_running_loop()
        except RuntimeError:
            target_loop = None

    if target_loop and target_loop.is_running():
        try:
            asyncio.run_coroutine_threadsafe(ws_manager.broadcast(packet), target_loop)
        except Exception as e:
            logger.debug(f"[INGESTION] Failed to broadcast websocket update: {e}")


class IngestionService:
    """
    Background MQTT ingestion subscriber.
    Consumes ignis/nodes/<node_id>/telemetry, processes incoming payloads,
    and monitors node heartbeat timeouts.
    """

    def __init__(self):
        self.client: Optional[mqtt.Client] = None
        self.is_running: bool = False
        self.main_loop: Optional[asyncio.AbstractEventLoop] = None
        self._heartbeat_task: Optional[asyncio.Task] = None

    def start(self, main_loop: Optional[asyncio.AbstractEventLoop] = None):
        if not settings.MQTT_INGESTION_ENABLED:
            logger.info("[INGESTION] MQTT Ingestion is disabled by configuration.")
            return

        self.main_loop = main_loop
        self.is_running = True

        try:
            self.client = mqtt.Client(
                mqtt.CallbackAPIVersion.VERSION2,
                client_id="ignis_backend_ingest"
            )

            if settings.MQTT_USER and settings.MQTT_PASSWORD:
                self.client.username_pw_set(settings.MQTT_USER, settings.MQTT_PASSWORD)

            self.client.on_connect = self._on_connect
            self.client.on_message = self._on_message
            self.client.on_disconnect = self._on_disconnect

            logger.info(
                f"[INGESTION] Connecting to MQTT broker at "
                f"{settings.MQTT_BROKER_HOST}:{settings.MQTT_BROKER_PORT}..."
            )
            # connect_async handles reconnects gracefully in the background
            self.client.connect_async(
                settings.MQTT_BROKER_HOST,
                settings.MQTT_BROKER_PORT,
                keepalive=60
            )
            self.client.loop_start()

            # Start heartbeat monitoring task if an event loop is running
            if self.main_loop and self.main_loop.is_running():
                self._heartbeat_task = self.main_loop.create_task(self._heartbeat_monitor_loop())

        except Exception as e:
            logger.warning(
                f"[INGESTION] Could not initialize MQTT subscriber ({e}). "
                f"Ingestion service will remain idle until broker is accessible."
            )

    def stop(self):
        self.is_running = False
        if self._heartbeat_task:
            self._heartbeat_task.cancel()
            self._heartbeat_task = None

        if self.client:
            try:
                self.client.loop_stop()
                self.client.disconnect()
            except Exception as e:
                logger.debug(f"[INGESTION] Error stopping MQTT client: {e}")
            self.client = None
        logger.info("[INGESTION] Ingestion service stopped.")

    def _on_connect(self, client, userdata, flags, rc, properties=None):
        if rc == 0:
            logger.info("[INGESTION] Connected to MQTT broker. Subscribing to 'ignis/nodes/+/telemetry'...")
            client.subscribe("ignis/nodes/+/telemetry")
        else:
            logger.warning(f"[INGESTION] MQTT connection returned non-zero code {rc}.")

    def _on_disconnect(self, client, userdata, flags, rc, properties=None):
        if rc != 0:
            logger.warning(f"[INGESTION] MQTT disconnected unexpectedly (rc={rc}). Reconnection in progress...")

    def _on_message(self, client, userdata, msg):
        try:
            topic_parts = msg.topic.split("/")
            if (
                len(topic_parts) != 4
                or topic_parts[0] != "ignis"
                or topic_parts[1] != "nodes"
                or topic_parts[3] != "telemetry"
            ):
                logger.debug(f"[INGESTION] Ignored unknown topic format: {msg.topic}")
                return

            node_id = topic_parts[2]
            payload_str = msg.payload.decode("utf-8")
            payload_dict = json.loads(payload_str)

            db = SessionLocal()
            try:
                process_telemetry_payload(node_id, payload_dict, db, main_loop=self.main_loop)
            except Exception:
                db.rollback()
                raise
            finally:
                db.close()

        except Exception as e:
            logger.error(f"[INGESTION] Failed to process incoming message from {msg.topic}: {e}", exc_info=True)

    async def _heartbeat_monitor_loop(self):
        """Periodically checks for nodes whose heartbeat has expired."""
        check_interval = max(5.0, min(15.0, settings.NODE_HEARTBEAT_TIMEOUT / 4))
        while self.is_running:
            try:
                await asyncio.sleep(check_interval)
                db = SessionLocal()
                try:
                    check_heartbeat_timeouts(db, settings.NODE_HEARTBEAT_TIMEOUT, main_loop=self.main_loop)
                except Exception:
                    db.rollback()
                    raise
                finally:
                    db.close()
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"[INGESTION] Error in heartbeat monitor loop: {e}", exc_info=True)


ingestion_service = IngestionService()
