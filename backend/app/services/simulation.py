import asyncio
import json
import logging
import math
import os
import random
import time
from datetime import datetime

import cv2
import numpy as np
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import SessionLocal
from app.models.alert import Alert
from app.models.detection import Detection
from app.models.node import Node
from app.models.sensor_data import SensorData
from app.services.websocket_manager import manager

logger = logging.getLogger(__name__)

class SensorSimulation:
    def __init__(self):
        self.is_running = False
        self._task = None
        self.active_scenario = settings.ACTIVE_SCENARIO
        self.ignited_nodes = set()
        self.ignition_start_times = {}
        self.node_states = {}
        self.accumulated_ignition = {}

    def start(self):
        if not self.is_running:
            self.is_running = True
            self._task = asyncio.create_task(self._run_loop())
            logger.info("Simulation service started.")

    def stop(self):
        if self.is_running:
            self.is_running = False
            if self._task:
                self._task.cancel()
            logger.info("Simulation service stopped.")

    def set_scenario(self, scenario: str):
        logger.info(f"Changing scenario from '{self.active_scenario}' to '{scenario}'")
        self.active_scenario = scenario
        self.ignited_nodes.clear()
        self.ignition_start_times.clear()
        self.accumulated_ignition.clear()

        # When switching scenarios, reset the non-static parameters to scenario baseline
        # but preserve the battery levels and node coordinate states
        db = SessionLocal()
        try:
            cfg = settings.SCENARIO_CONFIGS.get(scenario, settings.SCENARIO_CONFIGS["Normal"])
            for node_id, state in self.node_states.items():
                if state["status"] == "OFFLINE":
                    continue

                t_min, t_max = cfg["temp_range"]
                h_min, h_max = cfg["humidity_range"]
                s_min, s_max = cfg["smoke_range"]
                w_min, w_max = cfg["wind_speed_range"]

                state["temperature"] = random.uniform(t_min, t_max)
                state["humidity"] = random.uniform(h_min, h_max)
                state["smoke_ppm"] = random.uniform(s_min, s_max)
                state["wind_speed"] = random.uniform(w_min, w_max)
                state["wind_direction"] = random.choice(cfg["wind_directions"])
                state["flame"] = cfg["flame"]
                state["status"] = cfg["status"]

            # Sync back to DB immediately
            for node_id, state in self.node_states.items():
                db_node = db.query(Node).filter(Node.id == node_id).first()
                if db_node:
                    db_node.temperature = round(state["temperature"], 2)
                    db_node.humidity = round(state["humidity"], 2)
                    db_node.smoke_ppm = round(state["smoke_ppm"], 2)
                    db_node.wind_speed = round(state["wind_speed"], 2)
                    db_node.wind_direction = state["wind_direction"]
                    db_node.flame = state["flame"]
                    db_node.status = state["status"]
            db.commit()
        finally:
            db.close()

    def sync_nodes_from_db(self, db: Session):
        nodes = db.query(Node).all()
        for node in nodes:
            if node.id not in self.node_states:
                self.node_states[node.id] = {
                    "id": node.id,
                    "name": node.name,
                    "x": node.x,
                    "y": node.y,
                    "temperature": node.temperature,
                    "humidity": node.humidity,
                    "smoke_ppm": node.smoke_ppm,
                    "wind_speed": node.wind_speed,
                    "wind_direction": node.wind_direction,
                    "flame": node.flame,
                    "battery_level": node.battery_level,
                    "status": node.status
                }
            else:
                self.node_states[node.id]["name"] = node.name
                self.node_states[node.id]["x"] = node.x
                self.node_states[node.id]["y"] = node.y
                self.node_states[node.id]["battery_level"] = node.battery_level
                self.node_states[node.id]["status"] = node.status

        # Remove states for nodes deleted from DB
        db_ids = {node.id for node in nodes}
        to_delete = [nid for nid in self.node_states if nid not in db_ids]
        for nid in to_delete:
            del self.node_states[nid]
            if nid in self.ignited_nodes:
                self.ignited_nodes.remove(nid)
            self.ignition_start_times.pop(nid, None)

    def _ensure_initial_nodes(self, db: Session):
        if db.query(Node).count() == 0:
            logger.info("Database nodes table is empty. Seeding with INITIAL_NODES...")
            normal_cfg = settings.SCENARIO_CONFIGS["Normal"]
            t_min, t_max = normal_cfg["temp_range"]
            h_min, h_max = normal_cfg["humidity_range"]
            s_min, s_max = normal_cfg["smoke_range"]
            w_min, w_max = normal_cfg["wind_speed_range"]

            for node_cfg in settings.INITIAL_NODES:
                node = Node(
                    id=node_cfg["id"],
                    name=node_cfg["name"],
                    x=node_cfg["x"],
                    y=node_cfg["y"],
                    temperature=random.uniform(t_min, t_max),
                    humidity=random.uniform(h_min, h_max),
                    smoke_ppm=random.uniform(s_min, s_max),
                    wind_speed=random.uniform(w_min, w_max),
                    wind_direction=random.choice(normal_cfg["wind_directions"]),
                    flame=normal_cfg["flame"],
                    battery_level=100.0,
                    status=normal_cfg["status"],
                    last_active=datetime.utcnow()
                )
                db.add(node)
            db.commit()
            logger.info("Nodes seeded successfully.")

    async def _run_loop(self):
        while self.is_running:
            try:
                db = SessionLocal()
                try:
                    self._ensure_initial_nodes(db)
                    self.sync_nodes_from_db(db)
                    self._generate_simulated_readings(db)
                finally:
                    db.close()
                await asyncio.sleep(settings.SIMULATION_INTERVAL)
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Error in simulation loop: {e}", exc_info=True)
                await asyncio.sleep(settings.SIMULATION_INTERVAL)

    def _generate_simulated_readings(self, db: Session):
        current_time = time.time()
        updated_nodes_data = []

        # 1. Handle Fire Propagation triggers in Fire Ignition scenario
        if self.active_scenario == "Fire Ignition":
            # Ensure the source node starts igniting
            ignition_source = settings.FIRE_IGNITION_NODE
            if ignition_source in self.node_states and ignition_source not in self.ignited_nodes:
                self.ignited_nodes.add(ignition_source)
                self.ignition_start_times[ignition_source] = current_time
                logger.warning(f"Fire Ignition scenario started. Source node {ignition_source} is burning!")

                alert = Alert(
                    node_id=ignition_source,
                    severity="CRITICAL",
                    message="FIRE DETECTED: Heat and smoke spike detected at ignition source node.",
                    is_resolved=False
                )
                db.add(alert)
                db.commit()

            # Spread fire to neighbors using physics-based equations
            newly_ignited = set()
            from app.models.propagation import FirePropagationHistory

            for node_id, state in self.node_states.items():
                if node_id in self.ignited_nodes or state["status"] == "OFFLINE":
                    continue

                for fire_id in list(self.ignited_nodes):
                    fire_state = self.node_states[fire_id]
                    # Check if the active fire node has been burning for at least the spread delay
                    burning_duration = current_time - self.ignition_start_times.get(fire_id, current_time)
                    if burning_duration >= settings.FIRE_SPREAD_DELAY:
                        # Compute distance
                        distance = math.sqrt((state["x"] - fire_state["x"])**2 + (state["y"] - fire_state["y"])**2)

                        # Only propagate if within range
                        if distance <= settings.FIRE_SPREAD_RADIUS and distance > 0.0:
                            # 1. Directional Wind Alignment
                            # Vector from fire to target node
                            dx = state["x"] - fire_state["x"]
                            dy = state["y"] - fire_state["y"]
                            theta_ab = math.degrees(math.atan2(dy, dx))

                            # Convert wind direction string to angle
                            wind_directions_map = {
                                "N": 90.0, "NE": 45.0, "E": 0.0, "SE": 315.0,
                                "S": 270.0, "SW": 225.0, "W": 180.0, "NW": 135.0
                            }
                            wind_dir_str = fire_state.get("wind_direction", "N")
                            wind_angle = wind_directions_map.get(wind_dir_str, 90.0)

                            # Wind alignment multiplier (cosine of delta angle)
                            delta_angle = math.radians(wind_angle - theta_ab)
                            cos_align = math.cos(delta_angle)

                            # Higher wind speed amplifies spread in matching direction
                            wind_speed = fire_state.get("wind_speed", 0.0)
                            wind_factor = 1.0 + 0.05 * wind_speed * max(-0.5, cos_align)

                            # 2. Target Telemetry Factors (dry/hot accelerates)
                            temp_factor = max(0.1, min(3.0, state.get("temperature", 20.0) / 25.0))
                            hum_factor = max(0.1, min(3.0, (100.0 - state.get("humidity", 50.0)) / 50.0))

                            # 3. Distance Attenuation (inverse square)
                            dist_factor = min(1.0, 25.0 / (distance ** 2))

                            # Compute current step propagation contribution
                            rate = settings.PROPAGATION_BASE_RATE * wind_factor * temp_factor * hum_factor * dist_factor

                            # Add to accumulated score
                            self.accumulated_ignition[node_id] = self.accumulated_ignition.get(node_id, 0.0) + rate

                            # If threshold crossed, mark for ignition and record history
                            if self.accumulated_ignition[node_id] >= settings.PROPAGATION_THRESHOLD:
                                newly_ignited.add(node_id)

                                # Log to propagation database history
                                propagation_record = FirePropagationHistory(
                                    source_node_id=fire_id,
                                    target_node_id=node_id,
                                    distance=round(distance, 2),
                                    wind_speed=round(wind_speed, 2),
                                    wind_direction=wind_angle,
                                    spread_index=round(rate, 2),
                                    created_at=datetime.utcnow()
                                )
                                db.add(propagation_record)
                                db.commit()
                                break

            for node_id in newly_ignited:
                self.ignited_nodes.add(node_id)
                self.ignition_start_times[node_id] = current_time
                logger.warning(f"Fire spread to neighbor node: {node_id}")

                alert = Alert(
                    node_id=node_id,
                    severity="CRITICAL",
                    message="FIRE DETECTED: Physics propagation threshold exceeded. Sector ignited.",
                    is_resolved=False
                )
                db.add(alert)
                db.commit()

        # 2. Update telemetry states
        for node_id, state in self.node_states.items():
            # Check battery
            if state["battery_level"] <= 0.0:
                state["battery_level"] = 0.0
                state["status"] = "OFFLINE"
                state["flame"] = False

            # Update DB and skip telemetry for OFFLINE nodes
            if state["status"] == "OFFLINE":
                db_node = db.query(Node).filter(Node.id == node_id).first()
                if db_node:
                    db_node.status = "OFFLINE"
                    db_node.flame = False
                    db_node.battery_level = 0.0
                    db_node.last_active = datetime.utcnow()
                    db.add(db_node)
                continue

            cfg = settings.SCENARIO_CONFIGS.get(self.active_scenario, settings.SCENARIO_CONFIGS["Normal"])

            # Base Noise
            temp_noise = random.normalvariate(0.0, 0.4)
            humidity_noise = random.normalvariate(0.0, 0.8)
            smoke_noise = random.normalvariate(0.0, 1.5)
            wind_speed_noise = random.normalvariate(0.0, 0.5)

            drain_rate = settings.BATTERY_DRAIN_RATE_NORMAL

            if self.active_scenario == "Fire Ignition" and node_id in self.ignited_nodes:
                # Drains battery faster during fire transmissions
                drain_rate = settings.BATTERY_DRAIN_RATE_FIRE

                # Gradual dynamic changes
                state["temperature"] += settings.FIRE_TEMP_INCREASE_RATE + temp_noise
                state["humidity"] -= settings.FIRE_HUMIDITY_DECREASE_RATE + humidity_noise
                state["smoke_ppm"] += settings.FIRE_SMOKE_INCREASE_RATE + smoke_noise

                # Cap values
                state["temperature"] = min(state["temperature"], settings.FIRE_MAX_TEMP)
                state["humidity"] = max(state["humidity"], 0.0)
                state["smoke_ppm"] = min(state["smoke_ppm"], settings.FIRE_MAX_SMOKE)

                # Threshold check for active Flame
                if state["temperature"] >= settings.FIRE_FLAME_TEMP_THRESHOLD or state["smoke_ppm"] >= settings.FIRE_FLAME_SMOKE_THRESHOLD:
                    state["flame"] = True
                    state["status"] = "FIRE"
                else:
                    state["flame"] = False
                    state["status"] = "WARNING"

                w_min, w_max = cfg["wind_speed_range"]
                state["wind_speed"] = max(0.0, random.uniform(w_min, w_max) + wind_speed_noise)
                state["wind_direction"] = random.choice(cfg["wind_directions"])
            else:
                # Non-ignited nodes update (Normal walk towards baseline range)
                t_min, t_max = cfg["temp_range"]
                h_min, h_max = cfg["humidity_range"]
                s_min, s_max = cfg["smoke_range"]
                w_min, w_max = cfg["wind_speed_range"]

                target_t = random.uniform(t_min, t_max)
                target_h = random.uniform(h_min, h_max)
                target_s = random.uniform(s_min, s_max)
                target_w = random.uniform(w_min, w_max)

                # Smooth convergence with noise
                state["temperature"] = 0.8 * state["temperature"] + 0.2 * target_t + temp_noise
                state["humidity"] = 0.8 * state["humidity"] + 0.2 * target_h + humidity_noise
                state["smoke_ppm"] = 0.8 * state["smoke_ppm"] + 0.2 * target_s + smoke_noise
                state["wind_speed"] = 0.8 * state["wind_speed"] + 0.2 * target_w + wind_speed_noise

                # Force bounds
                state["temperature"] = max(-10.0, min(state["temperature"], 60.0))
                state["humidity"] = max(0.0, min(state["humidity"], 100.0))
                state["smoke_ppm"] = max(0.0, state["smoke_ppm"])
                state["wind_speed"] = max(0.0, state["wind_speed"])

                state["wind_direction"] = random.choice(cfg["wind_directions"])
                state["flame"] = cfg["flame"]

                # Warning status if parameters spike
                if state["smoke_ppm"] > 80.0 or state["temperature"] > 48.0:
                    state["status"] = "WARNING"
                else:
                    state["status"] = cfg["status"]

            # Battery level drain
            state["battery_level"] -= drain_rate
            if state["battery_level"] <= 0.0:
                state["battery_level"] = 0.0
                state["status"] = "OFFLINE"
                state["flame"] = False


            # 3. Chained Hybrid Risk Assessment & CV Confirmation Pipeline
            prevention_status = "SAFE"
            fuzzy_risk = "Low"
            fuzzy_conf = 0.0
            cv_confirmed = False
            image_url = None

            if state["status"] != "OFFLINE":
                # First, run FFPA heuristics + EDTA Decision tree fallbacks
                from app.services.prevention import evaluate_fire_risk
                prevention_status = evaluate_fire_risk(
                    state["temperature"],
                    state["humidity"],
                    state["smoke_ppm"],
                    state["wind_speed"],
                    state["flame"]
                )

                # Second, run Fuzzy risk engine
                from app.services.fuzzy_engine import evaluate_fuzzy_risk
                fuzzy_risk, fuzzy_conf = evaluate_fuzzy_risk(
                    state["temperature"],
                    state["humidity"],
                    state["smoke_ppm"],
                    state["wind_speed"]
                )
                print(f"PIPELINE EVAL: node_id={node_id}, state={state}, prevention_status={prevention_status}, fuzzy_risk={fuzzy_risk}")

                # Alert Service Trigger on elevated Fuzzy Risk
                if fuzzy_risk in ["High", "Extreme"]:
                    severity_map = "CRITICAL" if fuzzy_risk == "Extreme" else "HIGH"
                    from app.services.alert_service import alert_service
                    alert_service.trigger_alert(
                        db=db,
                        node_id=node_id,
                        severity=severity_map,
                        message=f"{fuzzy_risk.upper()} risk calculated by Fuzzy Risk Engine (Confidence: {fuzzy_conf:.2f}).",
                        coordinates=(state["x"], state["y"]),
                        temperature=state["temperature"]
                    )

                # Third, trigger Computer Vision Confirmation on elevated risk
                if prevention_status == "WARNING" or fuzzy_risk in ["High", "Extreme"]:
                    # Create dynamic mock camera frame matching current sensor telemetry
                    frame = np.zeros((240, 320, 3), dtype=np.uint8)
                    # Forest green baseline background
                    frame[:, :, 1] = 95
                    frame[:, :, 0] = 25
                    frame[:, :, 2] = 35

                    # Draw mock trees
                    for i in range(5):
                        cv2.circle(frame, (i * 70 + 40, 200), 25, (10, 110, 15), -1)
                        cv2.rectangle(frame, (i * 70 + 36, 200), (i * 70 + 44, 240), (15, 30, 45), -1)

                    # Overlay flame or smoke dynamically based on parameters
                    if state["flame"]:
                        cv2.circle(frame, (160, 150), 30, (0, 165, 255), -1) # Orange
                        cv2.circle(frame, (160, 160), 15, (0, 0, 255), -1)   # Red
                    if state["smoke_ppm"] > 70.0:
                        cv2.circle(frame, (160, 90), 45, (140, 140, 140), -1) # Gray smoke

                    # Run CV confirmation with YOLO
                    from app.services.cv_service import cv_service
                    annotated_img, detections, cv_fps = cv_service.process_frame(frame, "yolo")

                    has_fire_cv = any("fire" in d["class"] for d in detections)
                    has_smoke_cv = any("smoke" in d["class"] for d in detections)

                    if has_fire_cv or has_smoke_cv:
                        cv_confirmed = True
                        # Save image to public static directory
                        os.makedirs(settings.DETECTION_OUTPUT_DIR, exist_ok=True)
                        filename = f"node_{node_id}_confirmed.jpg"
                        filepath = os.path.join(settings.DETECTION_OUTPUT_DIR, filename)
                        cv2.imwrite(filepath, annotated_img)
                        image_url = f"/static/annotated/{filename}"

                        # Save detection log in SQL
                        max_conf = max([d["confidence"] for d in detections]) if detections else 0.0
                        db_detection = Detection(
                            node_id=node_id,
                            image_url=image_url,
                            has_fire=has_fire_cv,
                            has_smoke=has_smoke_cv,
                            confidence=round(max_conf, 2),
                            bounding_boxes=json.dumps([d["box"] for d in detections])
                        )
                        db.add(db_detection)

                        # Elevate node status and register active burning
                        state["status"] = "FIRE"
                        state["flame"] = True
                        if node_id not in self.ignited_nodes:
                            self.ignited_nodes.add(node_id)
                            self.ignition_start_times[node_id] = current_time

                        # Raise CRITICAL Alert if no active alert exists for this node
                        from app.services.alert_service import alert_service
                        alert_service.trigger_alert(
                            db=db,
                            node_id=node_id,
                            severity="CRITICAL",
                            message=f"CRITICAL: Fire and Smoke confirmed by computer vision analysis at node {node_id}.",
                            coordinates=(state["x"], state["y"]),
                            temperature=state["temperature"]
                        )

            # 4. Save Node State to DB
            db_node = db.query(Node).filter(Node.id == node_id).first()
            if db_node:
                db_node.temperature = round(state["temperature"], 2)
                db_node.humidity = round(state["humidity"], 2)
                db_node.smoke_ppm = round(state["smoke_ppm"], 2)
                db_node.wind_speed = round(state["wind_speed"], 2)
                db_node.wind_direction = state["wind_direction"]
                db_node.flame = state["flame"]
                db_node.battery_level = round(state["battery_level"], 2)
                db_node.status = state["status"]
                db_node.last_active = datetime.utcnow()
                db.add(db_node)

            # 5. Save Telemetry Log to DB
            sensor_log = SensorData(
                node_id=node_id,
                temperature=round(state["temperature"], 2),
                humidity=round(state["humidity"], 2),
                smoke_ppm=round(state["smoke_ppm"], 2),
                wind_speed=round(state["wind_speed"], 2),
                wind_direction=state["wind_direction"],
                flame=state["flame"],
                battery_level=round(state["battery_level"], 2),
                status=state["status"]
            )
            db.add(sensor_log)

            updated_nodes_data.append({
                "id": node_id,
                "name": state["name"],
                "x": state["x"],
                "y": state["y"],
                "temperature": round(state["temperature"], 2),
                "humidity": round(state["humidity"], 2),
                "smoke_ppm": round(state["smoke_ppm"], 2),
                "wind_speed": round(state["wind_speed"], 2),
                "wind_direction": state["wind_direction"],
                "flame": state["flame"],
                "battery_level": round(state["battery_level"], 2),
                "status": state["status"],
                "prevention_status": prevention_status,
                "fuzzy_risk": fuzzy_risk,
                "fuzzy_confidence": fuzzy_conf,
                "cv_confirmed": cv_confirmed,
                "image_url": image_url,
                "last_active": datetime.utcnow().isoformat()
            })

        db.commit()

        # 6. Broadcast telemetry to connected clients
        if updated_nodes_data:
            try:
                loop = asyncio.get_running_loop()
                loop.create_task(manager.broadcast({
                    "type": "telemetry_update",
                    "scenario": self.active_scenario,
                    "timestamp": datetime.utcnow().isoformat(),
                    "nodes": updated_nodes_data
                }))
            except RuntimeError:
                # Fallback if there is no running event loop (e.g., in synchronous tests)
                pass


simulation_service = SensorSimulation()
