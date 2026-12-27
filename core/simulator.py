import asyncio
import logging
import random

from channels.db import database_sync_to_async
from channels.layers import get_channel_layer
from django.db import transaction

from .models import Ball, Match, Prediction
from .scoring import is_legal, points_for, summarise
from .teams import players, teams_for

OVERS, WICKETS, DELAY = 20, 10, 2.5
FIELDS = ["seq", "cycle", "innings", "over", "runs", "extra", "wicket", "batter", "bowler", "commentary"]
def message(ball, innings_balls, target=None):
    data = {f: getattr(ball, f) for f in FIELDS}
    teams = teams_for(ball.cycle)
    score = summarise(innings_balls)
    chase = None
    if ball.innings == 2 and target:
        chase = {"target": target, "need": max(0, target - score["runs"]),
                 "balls_left": OVERS * 6 - sum(map(is_legal, innings_balls))}
    return {"type": "ball", **data, "chase": chase, "batting": teams[ball.innings - 1],
            "bowling": teams[2 - ball.innings], "score": score}

def innings_of(match_id, cycle, innings):
    return list(Ball.objects.filter(match_id=match_id, cycle=cycle, innings=innings).values(*FIELDS))

def target_for(match_id, cycle):
    """Runs the second side needs to win."""
    return summarise(innings_of(match_id, cycle, 1))["runs"] + 1

def innings_done(balls, target=None):
    return (sum(map(is_legal, balls)) >= OVERS * 6
            or sum(b["wicket"] for b in balls) >= WICKETS
            or (target is not None and summarise(balls)["runs"] >= target))

def next_position(balls, last):
    """Return (cycle, innings, balls already bowled in that innings)."""
    if not last:
        return 1, 1, []
    target = target_for(last.match_id, last.cycle) if last.innings == 2 else None
    if not innings_done(balls, target):
        return last.cycle, last.innings, balls
    if last.innings == 1:
        return last.cycle, 2, []
    return last.cycle + 1, 1, []  # loop forever

def score_over(ball, balls, target=None):
    this_over = [b for b in balls if b["over"] == ball.over]
    if sum(map(is_legal, this_over)) < 6 and not innings_done(balls, target):
        return
    runs = sum(b["runs"] for b in this_over)
    pending = list(Prediction.objects.filter(
        match_id=ball.match_id, cycle=ball.cycle, innings=ball.innings, over=ball.over))
    for p in pending:
        p.points = points_for(p.bucket, runs)
    Prediction.objects.bulk_update(pending, ["points"])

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
    teams = teams_for(cycle)
    bat = players(teams[innings - 1])
    bowl_side = players(teams[2 - innings])
    Match.objects.filter(id=match_id).update(title=f"{teams[0]} v {teams[1]}")

    # Keep only the last 3 matches so replays stay small.
    Ball.objects.filter(match_id=match_id, cycle__lt=cycle - 2).delete()

    ball = Ball.objects.create(
        match_id=match_id, seq=last.seq + 1 if last else 1, cycle=cycle, innings=innings,
        over=legal // 6 + 1, runs=runs, extra=extra, wicket=wicket,
        batter=bat[min(wickets, 10)],  # simplified: no strike rotation
        bowler=bowl_side[6 + (legal // 6) % 5],
    )
    balls = balls + [{f: getattr(ball, f) for f in FIELDS}]
    target = target_for(match_id, cycle) if innings == 2 else None
    score_over(ball, balls, target)
    return message(ball, balls, target)

async def bowl_and_send(match_id="demo"):
    data = await database_sync_to_async(bowl)(match_id)
    await get_channel_layer().group_send(f"match_{match_id}", {"type": "ball", "data": data})
    from .ai import start_commentary
    start_commentary(match_id, data)  # runs after the ball is sent
    return data

async def run_forever():
    while True:
        try:
            await bowl_and_send()
        except Exception:
            logging.exception("simulator error")
        await asyncio.sleep(DELAY)