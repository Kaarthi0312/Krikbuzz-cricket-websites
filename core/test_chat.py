from unittest.mock import patch

from django.test import TestCase
from rest_framework.test import APIClient

from .models import Match, User

@patch("core.chat.ask_llm", return_value="ALLOW")
class ChatTests(TestCase):
    url = "/api/matches/demo/chat"

    def setUp(self):
        Match.objects.create(id="demo", title="Demo")
        self.client = APIClient()
        self.client.force_authenticate(User.objects.create_user("c@x.com", "pw", name="Fan"))

    def send(self, text="What a shot!"):
        return self.client.post(self.url, {"text": text}, format="json").status_code

    def test_rate_limit(self, _):
        self.assertEqual([self.send() for _ in range(6)], [201] * 5 + [429])

    def test_blocklist(self, _):
        self.assertEqual(self.send("you idiot"), 422)

    def test_llm_block_is_hidden(self, llm):
        llm.return_value = "BLOCK"
        self.assertEqual(self.send("something nasty"), 422)
        self.assertEqual(self.client.get(self.url).json()["messages"], [])