import asyncio
import json
import logging
from typing import Optional

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.core.config import settings
from app.services.websocket_manager import manager

logger = logging.getLogger(__name__)
router = APIRouter()


def _is_valid_token(tok: Optional[str]) -> bool:
    if not tok:
        return False
    valid_tokens = {settings.WS_TOKEN}
    if settings.API_KEY:
        valid_tokens.add(settings.API_KEY)
    return tok in valid_tokens


async def _heartbeat_sender(websocket: WebSocket):
    """Periodically sends ping frames to client to maintain alive status."""
    while True:
        await asyncio.sleep(settings.WS_HEARTBEAT_INTERVAL)
        try:
            await websocket.send_json({"type": "ping"})
        except Exception:
            break


@router.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    """
    Main WebSocket endpoint for real-time telemetry updates.
    Secured by requiring a token (either as ?token=... query parameter or as first message),
    enforcing a connection cap, and maintaining a heartbeat.
    """
    token_param = websocket.query_params.get("token")

    if token_param is not None:
        # Client supplied token via query string
        if not _is_valid_token(token_param):
            logger.warning("[WS] Connection rejected: invalid query token.")
            await websocket.close(code=1008, reason="Unauthorized: Invalid token")
            return

        if not manager.can_accept():
            logger.warning(
                f"[WS] Connection rejected: connection cap of {settings.WS_MAX_CONNECTIONS} reached."
            )
            await websocket.close(code=1008, reason="Connection cap reached")
            return

        await websocket.accept()
    else:
        # Token not in query param: accept and await auth message within 5s timeout
        if not manager.can_accept():
            logger.warning(
                f"[WS] Connection rejected: connection cap of {settings.WS_MAX_CONNECTIONS} reached."
            )
            await websocket.close(code=1008, reason="Connection cap reached")
            return

        await websocket.accept()
        try:
            auth_raw = await asyncio.wait_for(websocket.receive_text(), timeout=5.0)
            token = None
            try:
                msg = json.loads(auth_raw)
                if isinstance(msg, dict):
                    token = msg.get("token")
            except Exception:
                token = auth_raw.strip()

            if not _is_valid_token(token):
                logger.warning("[WS] Authentication failed: invalid first message token.")
                await websocket.close(code=1008, reason="Unauthorized: Invalid token")
                return
        except asyncio.TimeoutError:
            logger.warning("[WS] Authentication timed out waiting for auth token.")
            await websocket.close(code=1008, reason="Unauthorized: Auth timeout")
            return
        except Exception as e:
            logger.warning(f"[WS] Authentication failed: {e}")
            await websocket.close(code=1008, reason="Unauthorized")
            return

    manager.register(websocket)
    heartbeat_task = asyncio.create_task(_heartbeat_sender(websocket))

    try:
        while True:
            data = await websocket.receive_text()
            # Handle client ping/heartbeats
            try:
                parsed = json.loads(data)
                if isinstance(parsed, dict) and parsed.get("type") == "ping":
                    await websocket.send_json({"type": "pong"})
                    continue
            except json.JSONDecodeError:
                if data.strip().lower() == "ping":
                    await websocket.send_text("pong")
                    continue

            logger.debug(f"[WS] Received client message: {data}")
    except WebSocketDisconnect:
        logger.info("[WS] Client disconnected normally.")
    except Exception as e:
        logger.error(f"[WS] WebSocket error: {e}")
    finally:
        heartbeat_task.cancel()
        manager.disconnect(websocket)
