from fastapi import APIRouter, Depends

from app.api.v1.endpoints import alerts, detections, nodes, propagation, recipients, websocket
from app.core.dependencies import verify_api_key

api_router = APIRouter()

# Enforce unified API key authentication across all operational REST endpoints
api_router.include_router(
    nodes.router,
    prefix="/nodes",
    tags=["nodes"],
    dependencies=[Depends(verify_api_key)]
)
api_router.include_router(
    alerts.router,
    prefix="/alerts",
    tags=["alerts"],
    dependencies=[Depends(verify_api_key)]
)
api_router.include_router(
    recipients.router,
    prefix="/recipients",
    tags=["recipients"],
    dependencies=[Depends(verify_api_key)]
)
api_router.include_router(
    detections.router,
    prefix="/detections",
    tags=["detections"],
    dependencies=[Depends(verify_api_key)]
)
api_router.include_router(
    propagation.router,
    prefix="/propagation",
    tags=["propagation"],
    dependencies=[Depends(verify_api_key)]
)

# WebSocket endpoint manages its own authentication protocol (query token or first message)
api_router.include_router(websocket.router, tags=["websocket"])
