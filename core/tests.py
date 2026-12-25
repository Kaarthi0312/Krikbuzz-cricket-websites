from django.test import TestCase,SimpleTestCase

from .scoring import summarise

def ball(runs=0, extra="", wicket=False):
    return {"runs": runs, "extra": extra, "wicket": wicket}

class ScoringTests(SimpleTestCase):
    def test_wide_and_noball_add_runs_but_no_ball(self):
        score = summarise([ball(4), ball(1, "wide"), ball(1, "noball"), ball(wicket=True)])
        self.assertEqual(score, {"runs": 6, "wickets": 1, "overs": "0.2", "run_rate": 18.0})

    def test_six_legal_balls_make_an_over(self):
        self.assertEqual(summarise([ball(1)] * 6)["overs"], "1.0")

    def test_empty_innings(self):
        self.assertEqual(summarise([])["run_rate"], 0.0)

# Create your tests here.
