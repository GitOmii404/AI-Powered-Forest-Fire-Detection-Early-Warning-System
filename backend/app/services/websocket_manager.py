import logging
from typing import List

from fastapi import WebSocket

from app.core.config import settings

logger = logging.getLogger(__name__)


class ConnectionManager:
    """
    Manages active WebSocket client connections, connection caps,
    and thread-safe broadcasting.
    """

    def __init__(self):
        self.active_connections: List[WebSocket] = []

    def can_accept(self) -> bool:
        """Checks if active connections are within the configured cap."""
        return len(self.active_connections) < settings.WS_MAX_CONNECTIONS

    async def connect(self, websocket: WebSocket):
        """Accepts and registers a new WebSocket connection."""
        await websocket.accept()
        self.register(websocket)

    def register(self, websocket: WebSocket):
        """Registers an already-accepted WebSocket connection."""
        if websocket not in self.active_connections:
            self.active_connections.append(websocket)
            logger.info(
                f"[WS] Client registered. Active connections count: {len(self.active_connections)} "
                f"(max: {settings.WS_MAX_CONNECTIONS})"
            )

    def disconnect(self, websocket: WebSocket):
        """Deregisters a disconnected WebSocket client."""
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)
            logger.info(
                f"[WS] Client deregistered. Active connections count: {len(self.active_connections)}"
            )

    async def broadcast(self, message: dict):
        """
        Broadcasts a JSON message to all active WebSocket clients.
        Automatically disconnects stale or closed connections.
        """
        for connection in list(self.active_connections):
            try:
                await connection.send_json(message)
            except Exception as e:
                logger.debug(f"[WS] Error broadcasting to client ({e}). Disconnecting.")
                self.disconnect(connection)


manager = ConnectionManager()
