from django.db import IntegrityError, transaction
from django.db.models import Count, Q, Sum
from django.db.models.functions import Coalesce
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from .models import Ball, Match, Prediction
from .scoring import BUCKETS
from .simulator import OVERS, innings_of, next_position

def error(text, status):
    return Response({"error": [text]}, status=status)

@api_view(["POST"])
def predict(request, match_id):
    innings, over, bucket = (request.data.get(k) for k in ("innings", "over", "bucket"))
    if (type(innings) is not int or type(over) is not int
            or innings not in (1, 2) or not 1 <= over <= OVERS or bucket not in BUCKETS):
        return error(f"innings must be 1 or 2, over 1-{OVERS}, bucket one of {BUCKETS}", 400)

    with transaction.atomic():
        # Same row lock as the simulator, so an over cannot start while we save.
        if not Match.objects.select_for_update().filter(id=match_id).first():
            return error("Match not found", 404)
        last = Ball.objects.filter(match_id=match_id).order_by("-seq").first()
        cycle = 1
        if last:
            balls = innings_of(match_id, last.cycle, last.innings)
            cycle = next_position(balls, last)[0]  # moves on once a match has ended
            if cycle == last.cycle and (innings, over) <= (last.innings, last.over):
                return error("Predictions for this over are locked", 409)
        try:
            with transaction.atomic():
                Prediction.objects.create(match_id=match_id, user=request.user, cycle=cycle,
                                          innings=innings, over=over, bucket=bucket)
        except IntegrityError:
            return error("You already predicted this over", 409)
    return Response({"innings": innings, "over": over, "bucket": bucket}, status=201)

@api_view(["GET"])
@permission_classes([AllowAny])
def leaderboard(request, match_id):
    rows = (Prediction.objects.filter(match_id=match_id)
            .values("user_id", "user__name")
            .annotate(total=Coalesce(Sum("points"), 0), correct=Count("id", filter=Q(points=10)))
            .order_by("-total", "-correct", "user_id")[:50])
    return Response({"leaderboard": [
        {"rank": i, "name": r["user__name"], "points": r["total"], "correct": r["correct"]}
        for i, r in enumerate(rows, 1)]})