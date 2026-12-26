from django.test import TestCase

from .models import Ball
from .scorecard import match_card
from .simulator import bowl

class ChaseAndScorecardTests(TestCase):
    def test_full_match_has_result_and_matching_totals(self):
        data = bowl()
        while Ball.objects.filter(cycle=2).count() == 0:
            data = bowl()
        card = match_card(1)
        first, second = card["innings"]
        self.assertNotEqual(card["result"], "In progress")
        self.assertLessEqual(second["runs"], first["runs"] + 6)  # chase stops at target
        for inn in card["innings"]:
            self.assertEqual(sum(b["runs"] for b in inn["batters"]) + inn["extras"], inn["runs"])
            self.assertEqual(len(inn["batters"]) + len(inn["did_not_bat"]), 11)
