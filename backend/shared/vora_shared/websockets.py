import asyncio
import hashlib
import inspect
import json
import logging
from collections.abc import Callable
from typing import Any

from fastapi import HTTPException, WebSocket, WebSocketDisconnect
from fastapi.security import HTTPAuthorizationCredentials
from vora_shared.auth import authenticate
from vora_shared.config import get_settings

logger = logging.getLogger(__name__)


async def authenticate_ws(websocket: WebSocket, token: str | None, tenant_id: str | None):
    """Authenticates a WebSocket connection using the provided token and tenant ID."""
    if not token:
        logger.warning("[WS] No token provided")
        await websocket.close(code=1008)
        return None

    try:
        creds = HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)
        settings = get_settings()
        auth_user = await authenticate(creds, tenant_id, settings)
        return auth_user
    except HTTPException as e:
        logger.exception("[WS] Auth failed: %s", e.detail)
        await websocket.close(code=1008)
        return None


class WebSocketBroadcaster:
    """
    A generic pub/sub broadcaster that manages asyncio.Queue instances
    for connected WebSocket clients and sends them real-time updates.

    Usage:
        broadcaster = WebSocketBroadcaster()

        # In your websocket route:
        q = broadcaster.get_queue()
        try:
            while True:
                msg = await q.get()
                await websocket.send_json(msg)
        finally:
            broadcaster.remove_queue(q)

        # Somewhere else in your background tasks/events:
        broadcaster.broadcast({"status": "completed"})
    """

    def __init__(self) -> None:
        self._queues: set[asyncio.Queue] = set()

    def get_queue(self) -> asyncio.Queue:
        """Create and register a new queue for a WebSocket connection."""
        q: asyncio.Queue = asyncio.Queue()
        self._queues.add(q)
        return q

    def remove_queue(self, q: asyncio.Queue) -> None:
        """Remove a queue when the WebSocket disconnects."""
        self._queues.discard(q)

    def broadcast(self, message: Any) -> None:
        """Send a message to all connected WebSockets in this broadcaster."""
        if not self._queues:
            return

        for q in self._queues:
            try:
                q.put_nowait(message)
            except asyncio.QueueFull:
                logger.warning("Failed to broadcast message: WebSocket queue is full")


def _extract_poll_data(res: Any) -> dict | None:
    """Extract a JSON-serializable dictionary from a FastAPI response or raw dict."""
    if hasattr(res, "body"):
        return json.loads(res.body.decode("utf-8"))
    if isinstance(res, dict):
        return res
    return None


def _hash_poll_data(data: dict) -> str:
    """Compute a deterministic MD5 digest for change detection."""
    return hashlib.md5(
        json.dumps(data, sort_keys=True, default=str).encode(),
        usedforsecurity=False,
    ).hexdigest()


async def _poll_loop(websocket: WebSocket, poll_func: Callable, poll_interval: int) -> None:
    """Continuously poll `poll_func` and push updates to `websocket` when payload changes."""
    last_hash = None
    while True:
        poll_result = poll_func()
        res = await poll_result if inspect.isawaitable(poll_result) else poll_result
        data = _extract_poll_data(res)

        if data is not None:
            current_hash = _hash_poll_data(data)
            if current_hash != last_hash:
                await websocket.send_json(data)
                last_hash = current_hash

        await asyncio.sleep(poll_interval)


async def handle_polling_websocket(websocket: WebSocket, poll_func: Callable, poll_interval: int = 5):
    """
    A generic helper to handle WebSocket connections that poll a database or function.
    It accepts the connection, polls the provided `poll_func` every `poll_interval` seconds,
    computes an MD5 hash of the response data, and only sends data to the client if it has changed.
    It also concurrently listens for client disconnects to prevent memory leaks (zombie polling tasks).
    """
    await websocket.accept()
    poll_task = asyncio.create_task(_poll_loop(websocket, poll_func, poll_interval))

    try:
        while True:
            # Wait for client to send something or disconnect
            await websocket.receive_text()
    except WebSocketDisconnect:
        pass
    finally:
        poll_task.cancel()
