import logging

from fastapi import WebSocket, WebSocketDisconnect

logger = logging.getLogger(__name__)


class NotificationConnections:
    def __init__(self) -> None:
        self._connections: dict[str, set[WebSocket]] = {}

    def add(self, user_id: str, websocket: WebSocket) -> None:
        self._connections.setdefault(user_id, set()).add(websocket)

    def remove(self, user_id: str, websocket: WebSocket) -> None:
        user_connections = self._connections.get(user_id)
        if not user_connections:
            return
        user_connections.discard(websocket)
        if not user_connections:
            self._connections.pop(user_id, None)

    async def notify(self, user_id: str, notification_id: str) -> None:
        message = {"type": "notification.created", "notificationId": notification_id}
        for websocket in tuple(self._connections.get(user_id, ())):
            try:
                await websocket.send_json(message)
            except (WebSocketDisconnect, RuntimeError):
                logger.info("Removing disconnected notification websocket | user_id=%s", user_id)
                self.remove(user_id, websocket)


notification_connections = NotificationConnections()
