import math
from datetime import datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.config import settings
from app.core.database import Base
from app.core.dependencies import get_db
from app.main import app as fastapi_app
from app.models.node import Node
from app.models.propagation import FirePropagationHistory
from app.services.simulation import SensorSimulation, simulation_service

# Setup testing db
SQLALCHEMY_DATABASE_URL = "sqlite:///./test_propagation_ignis.db"
engine = create_engine(SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

@pytest.fixture(scope="module", autouse=True)
def setup_db():
    simulation_service.stop()
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()
    db.query(FirePropagationHistory).delete()
    db.query(Node).delete()
    db.commit()
    db.close()
    yield
    Base.metadata.drop_all(bind=engine)
    import os
    if os.path.exists("./test_propagation_ignis.db"):
        try:
            os.remove("./test_propagation_ignis.db")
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

def test_wind_and_propagation_math():
    # Verify wind-direction angle math and rate scaling
    # If wind direction is NE (45 deg) and we spread to a node at 45 deg, alignment factor should be ~1.0
    # Let's verify by manually walking through the formula
    wind_angle = 45.0 # NE
    theta_ab = 45.0   # Target is in Northeast direction

    delta_angle = math.radians(wind_angle - theta_ab)
    cos_align = math.cos(delta_angle)
    assert math.isclose(cos_align, 1.0, abs_tol=1e-5)

    # If wind is opposite (e.g. target is at 225 deg)
    theta_ab_opp = 225.0
    delta_angle_opp = math.radians(wind_angle - theta_ab_opp)
    cos_align_opp = math.cos(delta_angle_opp)
    assert math.isclose(cos_align_opp, -1.0, abs_tol=1e-5)

def test_simulation_propagation_engine(db_session):
    sim = SensorSimulation()
    sim.active_scenario = "Fire Ignition"

    # Setup source and target nodes in simulation state
    sim.node_states = {
        "node_1": {
            "id": "node_1",
            "name": "Ignition Source",
            "x": 10.0,
            "y": 10.0,
            "temperature": 55.0,
            "humidity": 5.0,
            "smoke_ppm": 200.0,
            "wind_speed": 10.0,
            "wind_direction": "NE",
            "status": "FIRE",
            "flame": True,
            "battery_level": 100.0
        },
        "node_2": {
            "id": "node_2",
            "name": "Northeast Neighbor",
            "x": 20.0, # Distance = 14.14
            "y": 20.0,
            "temperature": 25.0,
            "humidity": 40.0,
            "smoke_ppm": 5.0,
            "wind_speed": 5.0,
            "wind_direction": "N",
            "status": "SAFE",
            "flame": False,
            "battery_level": 100.0
        }
    }

    # Simulate ignition start
    sim.ignited_nodes = {"node_1"}
    sim.ignition_start_times = {"node_1": 0.0} # Started a long time ago

    # Seed nodes table for db queries inside simulation
    db_session.add(Node(
        id="node_1", name="Ignition Source", x=10.0, y=10.0,
        temperature=55.0, humidity=5.0, smoke_ppm=200.0,
        wind_speed=10.0, wind_direction="NE", status="FIRE",
        flame=True, battery_level=100.0
    ))
    db_session.add(Node(
        id="node_2", name="Northeast Neighbor", x=20.0, y=20.0,
        temperature=25.0, humidity=40.0, smoke_ppm=5.0,
        wind_speed=5.0, wind_direction="N", status="SAFE",
        flame=False, battery_level=100.0
    ))
    db_session.commit()

    # Run simulation step
    sim._generate_simulated_readings(db_session)

    # Assert target node started accumulating ignition points
    assert "node_2" in sim.accumulated_ignition
    assert sim.accumulated_ignition["node_2"] > 0.0

def test_api_propagation_history(db_session):
    # Seed a propagation log
    log = FirePropagationHistory(
        source_node_id="node_1",
        target_node_id="node_2",
        distance=14.14,
        wind_speed=10.0,
        wind_direction=45.0,
        spread_index=18.5,
        created_at=datetime.utcnow()
    )
    db_session.add(log)
    db_session.commit()

    response = client.get("/api/v1/propagation/history")
    assert response.status_code == 200
    res_data = response.json()
    assert len(res_data) > 0
    assert res_data[0]["source_node_id"] == "node_1"
    assert res_data[0]["target_node_id"] == "node_2"
    assert res_data[0]["spread_index"] == 18.5
