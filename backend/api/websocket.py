"""WebSocket connection manager + Redis pub/sub bridge.

Streams coaching alerts from Redis pub/sub to connected WebSocket clients.
"""
import asyncio
import json
import logging
from fastapi import WebSocket, WebSocketDisconnect
from fastapi import APIRouter

logger = logging.getLogger("neurotact.api.websocket")

router = APIRouter(tags=["WebSocket"])


class ConnectionManager:
    """Manages active WebSocket connections."""

    def __init__(self):
        self.active_connections: set[WebSocket] = set()
        self._pubsub_task: asyncio.Task | None = None

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.add(websocket)
        logger.info(f"WebSocket connected. Total: {len(self.active_connections)}")

    def disconnect(self, websocket: WebSocket):
        self.active_connections.discard(websocket)
        logger.info(f"WebSocket disconnected. Total: {len(self.active_connections)}")

    async def broadcast(self, message: dict):
        """Send message to all connected clients."""
        dead = set()
        for ws in self.active_connections:
            try:
                await ws.send_json(message)
            except Exception:
                dead.add(ws)
        self.active_connections -= dead

    async def send_personal(self, websocket: WebSocket, message: dict):
        try:
            await websocket.send_json(message)
        except Exception:
            self.active_connections.discard(websocket)

    @property
    def connection_count(self) -> int:
        return len(self.active_connections)


# Global manager instance
manager = ConnectionManager()


@router.websocket("/ws/coaching")
async def coaching_websocket(websocket: WebSocket):
    """WebSocket endpoint for live coaching alerts.
    
    Connects to Redis pub/sub and forwards coaching:alerts
    to the connected client in real-time.
    """
    await manager.connect(websocket)

    try:
        # Start Redis subscription for this client
        from ..db.redis import get_async_redis
        redis = await get_async_redis()
        pubsub = redis.pubsub()
        await pubsub.subscribe("coaching:alerts")

        # Run two tasks concurrently:
        # 1. Listen for Redis pub/sub messages → send to client
        # 2. Listen for client messages (keep-alive, commands)
        async def redis_listener():
            async for message in pubsub.listen():
                if message["type"] == "message":
                    try:
                        alerts = json.loads(message["data"])
                        await websocket.send_json({"type": "alerts", "data": alerts})
                    except Exception as e:
                        logger.debug(f"Error sending alert: {e}")
                        break

        async def client_listener():
            try:
                while True:
                    data = await websocket.receive_text()
                    # Handle client commands
                    try:
                        msg = json.loads(data)
                        if msg.get("type") == "ping":
                            await websocket.send_json({"type": "pong"})
                        elif msg.get("type") == "reset_cooldowns":
                            from ..coaching.rules import reset_match_state
                            reset_match_state()
                            await websocket.send_json({
                                "type": "info",
                                "message": "Cooldowns reset for new match"
                            })
                    except json.JSONDecodeError:
                        pass
            except WebSocketDisconnect:
                pass

        # Run both listeners
        redis_task = asyncio.create_task(redis_listener())
        client_task = asyncio.create_task(client_listener())

        done, pending = await asyncio.wait(
            [redis_task, client_task],
            return_when=asyncio.FIRST_COMPLETED
        )

        for task in pending:
            task.cancel()

    except WebSocketDisconnect:
        pass
    except Exception as e:
        logger.error(f"WebSocket error: {e}")
    finally:
        manager.disconnect(websocket)
        try:
            await pubsub.unsubscribe("coaching:alerts")
        except Exception:
            pass


@router.websocket("/ws/gsi")
async def gsi_live_websocket(websocket: WebSocket):
    """WebSocket endpoint for live GSI state streaming.
    
    Sends the latest GSI state to the client at regular intervals
    for the dashboard live view.
    """
    await manager.connect(websocket)

    try:
        from ..db.redis import get_async_redis
        redis = await get_async_redis()

        while True:
            # Poll Redis for latest state
            state = await redis.get("gsi:latest")
            if state:
                await websocket.send_json({
                    "type": "gsi_state",
                    "data": json.loads(state)
                })

            # Wait before next poll (500ms)
            await asyncio.sleep(0.5)

    except WebSocketDisconnect:
        pass
    except Exception as e:
        logger.debug(f"GSI WS error: {e}")
    finally:
        manager.disconnect(websocket)
