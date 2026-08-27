from typing import List
from fastapi import WebSocket
import json
from loguru import logger

class WebSocketManager:
    """Manage WebSocket connections and broadcasting"""
    def __init__(self):
        self.connections: List[WebSocket] = []

    async def connect(self, ws: WebSocket):
        await ws.accept()
        self.connections.append(ws)
        logger.info(f"WebSocket connected. Total: {len(self.connections)}")

    def disconnect(self, ws: WebSocket):
        if ws in self.connections:
            self.connections.remove(ws)
            logger.info(f"WebSocket disconnected. Total: {len(self.connections)}")

    async def broadcast(self, data: dict):
        """Broadcast data to all connected clients"""
        dead_connections = []
        message = json.dumps(data)
        for connection in self.connections:
            try:
                await connection.send_text(message)
            except Exception as e:
                logger.error(f"Error broadcasting to ws: {e}")
                dead_connections.append(connection)
        
        for dead in dead_connections:
            self.disconnect(dead)

    async def send_personal(self, ws: WebSocket, data: dict):
        """Send data to specific client"""
        try:
            await ws.send_json(data)
        except Exception as e:
            logger.error(f"Error sending personal message: {e}")
            self.disconnect(ws)
