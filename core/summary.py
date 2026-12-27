import re

from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from .llm import ask_llm
from .models import Ball
from .scorecard import match_card

cache = {}

def highlights(balls, card):
    bat = max(card["batters"], key=lambda b: b["runs"])
    bowl = max(card["bowlers"], key=lambda b: (b["wickets"], -b["runs"]))
    overs = {}
    for b in balls:
        overs[b.over] = overs.get(b.over, 0) + b.runs
    over = max(overs, key=overs.get)
    return [f"{bat['name']} top scored with {bat['runs']} from {bat['balls']} balls",
            f"{bowl['name']} took {bowl['wickets']} wickets for {bowl['runs']} runs",
            f"Over {over} was the most expensive, with {overs[over]} runs"]

@api_view(["GET"])
@permission_classes([AllowAny])
def summary(request):
    """AI summary of the most recently completed innings."""
    last = Ball.objects.filter(match_id="demo").order_by("-seq").first()
    if not last:
        return Response({"summary": None})
    card = match_card(last.cycle)
    if last.innings == 2:
        cycle, innings = last.cycle, 1 if card["result"] == "In progress" else 2
    else:
        cycle, innings = last.cycle - 1, 2
        card = match_card(cycle)
    if not card or len(card["innings"]) < innings:
        return Response({"summary": None})
    key = (cycle, innings)
    if key not in cache:
        part = card["innings"][innings - 1]
        balls = Ball.objects.filter(match_id="demo", cycle=cycle, innings=innings)
        points = highlights(balls, part)
        facts = f"{part['team']} scored {part['runs']}/{part['wickets']} in {part['overs']} overs. " + ". ".join(points)
        text = ask_llm("Summarise this cricket innings in two sentences using only these facts.", facts)
        if not text or not set(re.findall(r"\d+", text)) <= set(re.findall(r"\d+", facts)):
            text = f"{part['team']} finished on {part['runs']}/{part['wickets']} from {part['overs']} overs."
        cache[key] = {"team": part["team"], "innings": innings, "summary": text, "highlights": points}
    return Response(cache[key])