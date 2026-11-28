import os
import time

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.config import settings
from app.core.database import Base
from app.core.dependencies import get_db
from app.main import app as fastapi_app
from app.models.alert import Alert
from app.models.detection import Detection
from app.models.node import Node
from app.models.propagation import FirePropagationHistory
from app.services.simulation import simulation_service

# Setup testing db
SQLALCHEMY_DATABASE_URL = "sqlite:///./test_pipeline_ignis.db"
engine = create_engine(SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

import app.services.simulation


@pytest.fixture(autouse=True)
def patch_session_local(monkeypatch):
    monkeypatch.setattr(app.services.simulation, "SessionLocal", TestingSessionLocal)



@pytest.fixture(scope="module", autouse=True)
def setup_db():
    simulation_service.stop()
    print("METADATA TABLES:", list(Base.metadata.tables.keys()))
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()
    db.query(Node).delete()
    db.query(Detection).delete()
    db.query(Alert).delete()
    db.query(FirePropagationHistory).delete()
    db.commit()
    db.close()
    yield
    Base.metadata.drop_all(bind=engine)
    if os.path.exists("./test_pipeline_ignis.db"):
        try:
            os.remove("./test_pipeline_ignis.db")
        except OSError:
            pass

@pytest.fixture
def db_session():
    connection = engine.connect()
    transaction = connection.begin()
    session = TestingSessionLocal(bind=connection)
    yield session
    session.close()
    transaction.rollback()
    connection.close()

@pytest.fixture(autouse=True)
def override_db(db_session):
    def _override_get_db():
        try:
            yield db_session
        finally:
            pass
    fastapi_app.dependency_overrides[get_db] = _override_get_db
    yield
    fastapi_app.dependency_overrides.clear()


def test_complete_backend_pipeline_flow(db_session):
    # Setup initial node in the DB (representing our Virtual Sensor)
    node_id = "node-1"
    db_session.add(Node(
        id=node_id,
        name="Pipeline Ridge Sector",
        x=10.0,
        y=10.0,
        temperature=49.0,
        humidity=12.0,
        smoke_ppm=95.0,
        wind_speed=20.0,
        wind_direction="NE",
        flame=False,
        battery_level=100.0,
        status="SAFE"
    ))
    db_session.commit()

    # Pre-initialize simulation node states
    simulation_service.sync_nodes_from_db(db_session)

    # 1. Switch to active Fire Ignition Scenario
    simulation_service.set_scenario("Fire Ignition")

    # Manually overwrite the simulated state to reflect an ongoing high risk fire
    simulation_service.node_states[node_id]["temperature"] = 52.0
    simulation_service.node_states[node_id]["humidity"] = 5.0
    simulation_service.node_states[node_id]["smoke_ppm"] = 110.0
    simulation_service.node_states[node_id]["flame"] = True
    simulation_service.ignited_nodes.add(node_id)
    simulation_service.ignition_start_times[node_id] = time.time() - 1000

    # 2. Run simulation step - Telemetry generates, FFPA & Fuzzy & CV run in series
    # Temporarily speed up propagation rate for test
    old_base_rate = settings.PROPAGATION_BASE_RATE
    settings.PROPAGATION_BASE_RATE = 200.0
    try:
        simulation_service._generate_simulated_readings(db_session)
    finally:
        settings.PROPAGATION_BASE_RATE = old_base_rate

    # 3. Assertions checking the full pipeline flow:

    # A. Node status updated to FIRE (confirming ignition)
    db_node = db_session.query(Node).filter(Node.id == node_id).first()
    assert db_node is not None
    assert db_node.status == "FIRE"
    assert db_node.flame is True

    # B. Confirmed Alert registered in Alert database table
    alerts = db_session.query(Alert).filter(Alert.node_id == node_id).all()
    assert len(alerts) > 0
    assert alerts[0].severity == "CRITICAL"

    # C. YOLO Computer Vision confirmation ran on the dynamically generated frame
    # and saved the annotated image to disk, creating a record in Detection history table
    detections = db_session.query(Detection).filter(Detection.node_id == node_id).all()
    assert len(detections) > 0
    assert detections[0].has_fire is True
    assert os.path.exists(os.path.join(settings.DETECTION_OUTPUT_DIR, f"node_{node_id}_confirmed.jpg"))
