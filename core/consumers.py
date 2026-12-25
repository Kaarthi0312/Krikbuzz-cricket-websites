from channels.generic.websocket import AsyncJsonWebsocketConsumer

class MatchConsumer(AsyncJsonWebsocketConsumer):
    async def connect(self):
        from urllib.parse import parse_qs
        q = parse_qs(self.scope["query_string"].decode())
        self.group = "match_" + q.get("matchId", ["demo"])[0]
        await self.channel_layer.group_add(self.group, self.channel_name)
        await self.accept()

    async def disconnect(self, code):
        await self.channel_layer.group_discard(self.group, self.channel_name)

    async def ball(self, event):
        await self.send_json(event["data"])