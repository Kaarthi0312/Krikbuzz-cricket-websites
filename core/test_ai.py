from unittest.mock import patch

from django.test import TestCase

from .ai import REFUSAL, answer, write_line
from .models import Ball, Match

BALL = {"batter": "A", "bowler": "B", "runs": 4, "extra": "", "wicket": False}

class AiTests(TestCase):
    def setUp(self):
        Match.objects.create(id="demo", title="Demo")
        Ball.objects.create(match_id="demo", seq=1, innings=1, over=1, **BALL)

    def test_answers_come_from_data(self):
        self.assertEqual(answer("demo", "TOP_SCORER"), "A: 4 runs.")

    def test_unsupported_is_refused(self):
        self.assertEqual(answer("demo", "UNSUPPORTED"), REFUSAL)

    @patch("core.ai.ask_llm", return_value="His 50th run!")
    def test_invented_number_is_rejected(self, _):
        self.assertEqual(write_line(BALL), "B to A: FOUR!")