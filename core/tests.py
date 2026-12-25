from django.test import SimpleTestCase, TestCase
from rest_framework.test import APIClient

from .models import Ball, Prediction, User
from .scoring import is_legal, points_for, summarise
from .simulator import bowl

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

    def test_points(self):
        self.assertEqual([points_for("0-5", r) for r in (5, 6, 11)], [10, 3, 0])

class PredictionTests(TestCase):
    url = "/api/matches/demo/predictions"

    def setUp(self):
        bowl()  # over 1 of innings 1 has started
        self.client = APIClient()
        self.client.force_authenticate(User.objects.create_user("f@x.com", "pw", name="Fan"))

    def predict(self, over):
        body = {"innings": 1, "over": over, "bucket": "6-10"}
        return self.client.post(self.url, body, format="json").status_code

    def test_started_over_is_locked(self):
        self.assertEqual(self.predict(1), 409)

    def test_no_double_prediction(self):
        self.assertEqual([self.predict(2), self.predict(2)], [201, 409])

    def test_scored_when_over_ends(self):
        self.predict(2)
        while sum(is_legal({"extra": b.extra}) for b in Ball.objects.filter(over=2)) < 6:
            bowl()
        runs = sum(b.runs for b in Ball.objects.filter(over=2))
        self.assertEqual(Prediction.objects.get().points, points_for("6-10", runs))
        rows = self.client.get("/api/matches/demo/leaderboard").json()["leaderboard"]
        self.assertEqual(rows[0]["points"], points_for("6-10", runs))

# Create your tests here.
