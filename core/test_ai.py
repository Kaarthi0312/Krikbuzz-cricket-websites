from unittest.mock import patch

from django.test import TestCase

from .ai import REFUSAL, answer, write_lines
from .models import Ball, Match
from .teams import players, teams_for

BALL = {"seq": 1, "batter": "A", "bowler": "B", "runs": 4, "extra": "", "wicket": False}

class AiTests(TestCase):
    def setUp(self):
        Match.objects.create(id="demo", title="Demo")
        self.batter = players(teams_for(1)[0])[0]
        self.bowler = players(teams_for(1)[1])[6]
        Ball.objects.create(match_id="demo", innings=1, over=1,
                            **{**BALL, "batter": self.batter, "bowler": self.bowler})

    def test_answers_come_from_data(self):
        self.assertEqual(answer("demo", "TOP_SCORER"), f"{self.batter}: 4 runs.")

    def test_named_player(self):
        reply = answer("demo", "PLAYER_RUNS", f"How many runs has {self.batter} scored?")
        self.assertEqual(reply, f"{self.batter}: 4 runs from 1 balls.")

    def test_unknown_player_and_over_filter_are_refused(self):
        self.assertEqual(answer("demo", "PLAYER_RUNS", "runs by Nobody?"), REFUSAL)
        self.assertEqual(answer("demo", "SCORE", "score after over 5?"), REFUSAL)

    @patch("core.ai.ask_llm", return_value='{"1": "His 50th run!"}')
    def test_invented_number_is_rejected(self, _):
        self.assertEqual(write_lines([BALL]), {1: "B to A: FOUR!"})

    @patch("core.ai.ask_llm", return_value='```json\n{"1": "Cracked away!", "2": "Lovely!"}\n```')
    def test_one_request_covers_several_balls(self, llm):
        self.assertEqual(write_lines([BALL, {**BALL, "seq": 2}]), {1: "Cracked away!", 2: "Lovely!"})
        llm.assert_called_once()