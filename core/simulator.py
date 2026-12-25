import asyncio
import logging
import random

from channels.db import database_sync_to_async
from channels.layers import get_channel_layer
from django.db import transaction

from .models import Ball, Match
from .scoring import is_legal, summarise

OVERS, WICKETS, DELAY = 5, 10, 2.5
FIELDS = ["seq", "cycle", "innings", "over", "runs", "extra", "wicket", "batter", "bowler"]
TEAMS = {
    1: [f"Lions {n}" for n in range(1, 12)],
    2: [f"Tigers {n}" for n in range(1, 12)],
}

def message(ball, innings_balls):
    data = {f: getattr(ball, f) for f in FIELDS}
    return {"type": "ball", **data, "score": summarise(innings_balls)}

def innings_of(match_id, cycle, innings):
    return list(Ball.objects.filter(match_id=match_id, cycle=cycle, innings=innings).values(*FIELDS))

def next_position(balls, last):
    """Return (cycle, innings, balls already bowled in that innings)."""
    if not last:
        return 1, 1, []
    done = sum(map(is_legal, balls)) >= OVERS * 6 or sum(b["wicket"] for b in balls) >= WICKETS
    if not done:
        return last.cycle, last.innings, balls
    if last.innings == 1:
        return last.cycle, 2, []
    return last.cycle + 1, 1, []  # loop forever

@transaction.atomic
def bowl(match_id="demo"):
    Match.objects.get_or_create(id=match_id, defaults={"title": "Lions v Tigers"})
    Match.objects.select_for_update().get(id=match_id)  # one writer at a time
    last = Ball.objects.filter(match_id=match_id).order_by("-seq").first()
    previous = innings_of(match_id, last.cycle, last.innings) if last else []
    cycle, innings, balls = next_position(previous, last)

    legal = sum(map(is_legal, balls))
    wickets = sum(b["wicket"] for b in balls)
    extra = random.choices(["", "wide", "noball"], [94, 4, 2])[0]
    wicket = not extra and random.random() < 0.06
    runs = 1 if extra else 0 if wicket else random.choices([0, 1, 2, 3, 4, 6], [35, 35, 12, 2, 11, 5])[0]
    bat = TEAMS[innings]
    bowl_side = TEAMS[3 - innings]

    ball = Ball.objects.create(
        match_id=match_id, seq=last.seq + 1 if last else 1, cycle=cycle, innings=innings,
        over=legal // 6 + 1, runs=runs, extra=extra, wicket=wicket,
        batter=bat[min(wickets, 10)],  # simplified: no strike rotation
        bowler=bowl_side[6 + (legal // 6) % 5],
    )
    return message(ball, balls + [{f: getattr(ball, f) for f in FIELDS}])

async def bowl_and_send(match_id="demo"):
    data = await database_sync_to_async(bowl)(match_id)
    await get_channel_layer().group_send(f"match_{match_id}", {"type": "ball", "data": data})
    return data

async def run_forever():
    while True:
        try:
            await bowl_and_send()
        except Exception:
            logging.exception("simulator error")
        await asyncio.sleep(DELAY)