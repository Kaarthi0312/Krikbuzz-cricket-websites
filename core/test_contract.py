from unittest.mock import patch

from channels.db import database_sync_to_async
from channels.testing import WebsocketCommunicator
from django.test import TestCase, TransactionTestCase
from rest_framework.test import APIClient

from config.asgi import router
from .models import User
from .simulator import bowl

@patch("core.chat.ask_llm", return_value="ALLOW")
@patch("core.ai.ask_llm", return_value="TOP_SCORER")
class ContractTests(TestCase):
    def test_rest_contract(self, *_):
        c, m = APIClient(), "/api/matches/demo"
        self.assertEqual(c.get("/api/health").json(), {"status": "ok"})
        body = {"email": "t@x.com", "password": "Str0ng-pass!", "name": "T"}
        self.assertIn("token", c.post("/api/auth/signup", body, format="json").json())
        login = c.post("/api/auth/login", body, format="json").json()
        self.assertEqual(login["user"]["role"], "fan")
        bowl()
        self.assertEqual(c.get("/api/matches").status_code, 200)
        self.assertEqual(c.get(f"{m}/balls?since=0").json()["balls"][0]["seq"], 1)
        self.assertEqual(c.post(f"{m}/simulate").status_code, 401)
        c.credentials(HTTP_AUTHORIZATION=f"Bearer {login['token']}")
        self.assertEqual(c.post(f"{m}/simulate").status_code, 403)
        pick = {"innings": 1, "over": 2, "bucket": "0-5"}
        self.assertEqual(c.post(f"{m}/predictions", pick, format="json").status_code, 201)
        self.assertIn("leaderboard", c.get(f"{m}/leaderboard").json())
        self.assertEqual(c.post(f"{m}/chat", {"text": "hi"}, format="json").status_code, 201)
        self.assertIn("answer", c.post(f"{m}/ask", {"question": "top scorer?"}, format="json").json())

class SocketTests(TransactionTestCase):
    async def test_replay_after_since(self):
        for _ in range(3):
            await database_sync_to_async(bowl)()
        ws = WebsocketCommunicator(router, "/ws?matchId=demo&since=1")
        self.assertTrue((await ws.connect())[0])
        got = [await ws.receive_json_from() for _ in range(2)]
        self.assertEqual([(g["type"], g["seq"]) for g in got], [("ball", 2), ("ball", 3)])
        await ws.disconnect()