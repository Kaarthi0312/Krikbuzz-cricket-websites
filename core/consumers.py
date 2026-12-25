from urllib.parse import parse_qs

from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncJsonWebsocketConsumer

from .replay import balls_since

class MatchConsumer(AsyncJsonWebsocketConsumer):
    async def connect(self):
        q = parse_qs(self.scope["query_string"].decode())
        match_id = q.get("matchId", ["demo"])[0]
        since = q.get("since", [""])[0]
        if not (match_id.isascii() and match_id.replace("-", "").isalnum() and len(match_id) <= 40):
            return await self.close()
        self.group = f"match_{match_id}"
        self.last_seq = int(since) if since.isdecimal() else 0
        # Join first so nothing is missed. Live balls wait until connect() returns.
        await self.channel_layer.group_add(self.group, self.channel_name)
        await self.accept()
        for data in await database_sync_to_async(balls_since)(match_id, self.last_seq):
            await self.send_ball(data)

    async def send_ball(self, data):
        if data["seq"] > self.last_seq:  # drop duplicates
            self.last_seq = data["seq"]
            await self.send_json(data)

    async def disconnect(self, code):
        if hasattr(self, "group"):
            await self.channel_layer.group_discard(self.group, self.channel_name)

    async def ball(self, event):
        await self.send_ball(event["data"])

    async def chat_message(self, event):
        await self.send_json(event["data"])