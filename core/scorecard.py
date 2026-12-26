from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from .models import Ball
from .scoring import is_legal, summarise
from .simulator import FIELDS, OVERS, WICKETS
from .teams import players, teams_for

def innings_card(balls, batting, bowling):
    bat, bowl = {}, {}
    for b in balls:
        p = bat.setdefault(b["batter"], {"name": b["batter"], "runs": 0, "balls": 0, "fours": 0, "sixes": 0, "out": False})
        q = bowl.setdefault(b["bowler"], {"name": b["bowler"], "legal": 0, "runs": 0, "wickets": 0})
        off_bat = 0 if b["extra"] else b["runs"]
        p["runs"] += off_bat
        p["balls"] += b["extra"] != "wide"
        p["fours"] += off_bat == 4
        p["sixes"] += off_bat == 6
        p["out"] = p["out"] or b["wicket"]
        q["legal"] += is_legal(b)
        q["runs"] += b["runs"]
        q["wickets"] += b["wicket"]
    for q in bowl.values():
        legal = q.pop("legal")
        q["overs"] = f"{legal // 6}.{legal % 6}"
    return {"team": batting, "bowling_team": bowling, **summarise(balls),
            "extras": sum(b["runs"] for b in balls if b["extra"]),
            "batters": list(bat.values()), "bowlers": list(bowl.values()),
            "did_not_bat": [n for n in players(batting) if n not in bat]}

def match_card(cycle):
    balls = list(Ball.objects.filter(match_id="demo", cycle=cycle).order_by("seq").values(*FIELDS))
    if not balls:
        return None
    teams = teams_for(cycle)
    parts = [[b for b in balls if b["innings"] == i] for i in (1, 2)]
    cards = [innings_card(p, teams[i], teams[1 - i]) for i, p in enumerate(parts) if p]
    result = "In progress"
    if len(cards) == 2:
        first, second = cards
        over = sum(map(is_legal, parts[1])) >= OVERS * 6 or second["wickets"] >= WICKETS
        if second["runs"] > first["runs"]:
            result = f"{teams[1]} won by {WICKETS - second['wickets']} wickets"
        elif over:
            margin = first["runs"] - second["runs"]
            result = f"{teams[0]} won by {margin} runs" if margin else "Match tied"
    return {"id": cycle, "title": f"{teams[0]} v {teams[1]}", "result": result, "innings": cards}

@api_view(["GET"])
@permission_classes([AllowAny])
def history(request):
    last = Ball.objects.filter(match_id="demo").order_by("-seq").first()
    cycles = range(last.cycle, max(0, last.cycle - 10), -1) if last else []
    cards = filter(None, map(match_card, cycles))
    return Response({"matches": [{k: c[k] for k in ("id", "title", "result")} for c in cards]})

@api_view(["GET"])
@permission_classes([AllowAny])
def scorecard(request, cycle):
    card = match_card(cycle)
    return Response(card) if card else Response({"error": ["Match not found"]}, status=404)
