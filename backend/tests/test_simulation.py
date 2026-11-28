
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

import app.services.simulation
from app.core.config import settings

# Setup test database
from app.core.database import Base
from app.core.dependencies import get_db
from app.main import app as fastapi_app
from app.models.alert import Alert
from app.models.detection import Detection
from app.models.node import Node
from app.models.sensor_data import SensorData
from app.services.simulation import simulation_service

# Create testing engine and session
SQLALCHEMY_DATABASE_URL = "sqlite:///./test_ignis.db"
engine = create_engine(
    SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False}
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

@pytest.fixture(autouse=True)
def patch_session_local(monkeypatch):
    monkeypatch.setattr(app.services.simulation, "SessionLocal", TestingSessionLocal)

@pytest.fixture(scope="module", autouse=True)
def setup_db():
    # Create test tables
    simulation_service.stop()
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()
    # Clean tables
    db.query(SensorData).delete()
    db.query(Alert).delete()
    db.query(Detection).delete()
    db.query(Node).delete()
    db.commit()
    db.close()
    yield
    Base.metadata.drop_all(bind=engine)
    import os
    if os.path.exists("./test_ignis.db"):
        try:
            os.remove("./test_ignis.db")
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

client = TestClient(fastapi_app, headers={"X-API-Key": settings.API_KEY})

def test_initial_seeding_and_normal_scenario(db_session):
    # Ensure simulator has seeded/synced nodes
    simulation_service._ensure_initial_nodes(db_session)
    simulation_service.sync_nodes_from_db(db_session)

    assert db_session.query(Node).count() > 0
    node = db_session.query(Node).filter(Node.id == "node-1").first()
    assert node is not None
    assert node.status == "SAFE"
    assert node.battery_level == 100.0

    # Run one simulation step
    simulation_service.set_scenario("Normal")
    simulation_service._generate_simulated_readings(db_session)

    # Assert values changed and sensor log is recorded
    db_session.refresh(node)
    assert 17.0 <= node.temperature <= 27.0
    assert db_session.query(SensorData).filter(SensorData.node_id == "node-1").count() > 0

def test_heat_wave_scenario(db_session):
    simulation_service._ensure_initial_nodes(db_session)
    simulation_service.sync_nodes_from_db(db_session)

    simulation_service.set_scenario("Heat Wave")
    simulation_service._generate_simulated_readings(db_session)

    node = db_session.query(Node).filter(Node.id == "node-1").first()
    assert node.temperature >= 37.0
    assert node.humidity <= 21.0
    assert node.status == "WARNING"

def test_fire_ignition_and_spread(db_session):
    simulation_service._ensure_initial_nodes(db_session)
    simulation_service.sync_nodes_from_db(db_session)

    # Switch to Fire Ignition scenario
    simulation_service.set_scenario("Fire Ignition")

    # Run step - Ignition source should catch fire
    import time
    simulation_service._generate_simulated_readings(db_session)

    node_1 = db_session.query(Node).filter(Node.id == "node-1").first()
    assert "node-1" in simulation_service.ignited_nodes
    assert node_1.temperature > 20.0
    assert db_session.query(Alert).filter(Alert.node_id == "node-1").count() > 0

    # Neighbor (node-5, distance ~7.6 <= 15.0) should not ignite yet
    assert "node-5" not in simulation_service.ignited_nodes

    # Fast-forward time to past FIRE_SPREAD_DELAY and temporarily boost base rate for immediate trigger
    simulation_service.ignition_start_times["node-1"] = time.time() - 10.0
    old_base_rate = settings.PROPAGATION_BASE_RATE
    settings.PROPAGATION_BASE_RATE = 1000.0
    try:
        # Run step again - node-5 should now catch fire
        simulation_service._generate_simulated_readings(db_session)
    finally:
        settings.PROPAGATION_BASE_RATE = old_base_rate

    assert "node-5" in simulation_service.ignited_nodes
    assert db_session.query(Alert).filter(Alert.node_id == "node-5").count() > 0

def test_battery_drain_and_offline(db_session):
    simulation_service._ensure_initial_nodes(db_session)
    simulation_service.sync_nodes_from_db(db_session)

    node = db_session.query(Node).filter(Node.id == "node-1").first()
    simulation_service.node_states["node-1"]["battery_level"] = 0.001

    simulation_service._generate_simulated_readings(db_session)

    db_session.refresh(node)
    assert node.battery_level == 0.0
    assert node.status == "OFFLINE"

def test_rest_api_endpoints(db_session):
    simulation_service._ensure_initial_nodes(db_session)

    # GET nodes
    response = client.get("/api/v1/nodes/")
    assert response.status_code == 200
    nodes_data = response.json()
    assert len(nodes_data) > 0

    # GET scenario
    response = client.get("/api/v1/nodes/scenario")
    assert response.status_code == 200
    assert "scenario" in response.json()

    # POST scenario
    response = client.post("/api/v1/nodes/scenario?scenario=Dry Weather")
    assert response.status_code == 200
    assert response.json()["scenario"] == "Dry Weather"
    assert simulation_service.active_scenario == "Dry Weather"

    # POST invalid scenario
    response = client.post("/api/v1/nodes/scenario?scenario=InvalidScenarioName")
    assert response.status_code == 400

    # PATCH node properties
    response = client.patch("/api/v1/nodes/node-1", json={"name": "Custom Ridge Sector"})
    assert response.status_code == 200
    assert response.json()["name"] == "Custom Ridge Sector"

    # GET specific node
    response = client.get("/api/v1/nodes/node-1")
    assert response.status_code == 200
    assert response.json()["name"] == "Custom Ridge Sector"
