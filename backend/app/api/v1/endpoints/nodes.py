from datetime import datetime
from typing import List

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_db
from app.models.node import Node
from app.models.sensor_data import SensorData
from app.schemas.node import NodeCreate, NodeResponse, NodeUpdate
from app.schemas.sensor_data import SensorDataResponse
from app.services.simulation import simulation_service

router = APIRouter()

@router.get("/", response_model=List[NodeResponse])
def get_nodes(db: Session = Depends(get_db)):
    """
    Get all simulated sensor nodes in the network.
    """
    return db.query(Node).all()

@router.get("/scenario")
def get_scenario():
    """
    Get the currently active simulation scenario.
    """
    return {"scenario": simulation_service.active_scenario}

@router.post("/scenario")
def set_scenario(scenario: str):
    """
    Change the current active simulation scenario dynamically.
    """
    valid_scenarios = [
        "Normal", "Heat Wave", "Dry Weather", "Smoke Build-up",
        "Fire Ignition", "Heavy Rain", "Strong Wind"
    ]
    if scenario not in valid_scenarios:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid scenario. Choose from: {', '.join(valid_scenarios)}"
        )
    simulation_service.set_scenario(scenario)
    return {"status": "success", "scenario": scenario}

@router.get("/{node_id}", response_model=NodeResponse)
def get_node(node_id: str, db: Session = Depends(get_db)):
    """
    Get detailed properties for a specific sensor node.
    """
    db_node = db.query(Node).filter(Node.id == node_id).first()
    if not db_node:
        raise HTTPException(status_code=404, detail="Node not found")
    return db_node


@router.get("/{node_id}/history", response_model=List[SensorDataResponse])
def get_node_sensor_history(
    node_id: str,
    limit: int = Query(50, ge=1, le=500, description="Max telemetry records to return"),
    offset: int = Query(0, ge=0, description="Telemetry records to skip"),
    db: Session = Depends(get_db)
):
    """
    Get paginated sensor telemetry history for a specific node.
    """
    db_node = db.query(Node).filter(Node.id == node_id).first()
    if not db_node:
        raise HTTPException(status_code=404, detail="Node not found")

    return (
        db.query(SensorData)
        .filter(SensorData.node_id == node_id)
        .order_by(SensorData.created_at.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )

@router.post("/", response_model=NodeResponse, status_code=status.HTTP_201_CREATED)
def create_node(node: NodeCreate, db: Session = Depends(get_db)):
    """
    Provision a new virtual sensor node.
    """
    db_node = db.query(Node).filter(Node.id == node.id).first()
    if db_node:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Node with ID '{node.id}' already exists."
        )

    new_node = Node(
        id=node.id,
        name=node.name,
        x=node.x,
        y=node.y,
        temperature=node.temperature,
        humidity=node.humidity,
        smoke_ppm=node.smoke_ppm,
        wind_speed=node.wind_speed,
        wind_direction=node.wind_direction,
        flame=node.flame,
        battery_level=node.battery_level,
        status=node.status,
        last_active=datetime.utcnow()
    )
    db.add(new_node)
    db.commit()
    db.refresh(new_node)

    # Notify simulation service to sync
    simulation_service.sync_nodes_from_db(db)

    return new_node

@router.patch("/{node_id}", response_model=NodeResponse)
def update_node(node_id: str, node: NodeUpdate, db: Session = Depends(get_db)):
    """
    Modify properties of an existing sensor node.
    """
    db_node = db.query(Node).filter(Node.id == node_id).first()
    if not db_node:
        raise HTTPException(status_code=404, detail="Node not found")

    update_data = node.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(db_node, key, value)

    db_node.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(db_node)

    # Notify simulation service to sync
    simulation_service.sync_nodes_from_db(db)

    return db_node

