from asgiref.sync import async_to_sync
from django.db.models import Max
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny, BasePermission
from rest_framework.response import Response

from .models import Match
from .replay import balls_since
from .simulator import bowl_and_send

class IsAdmin(BasePermission):
    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and request.user.role == "admin")

@api_view(["GET"])
@permission_classes([AllowAny])
def matches(request):
    rows = Match.objects.annotate(last_seq=Max("ball__seq")).values("id", "title", "last_seq")
    return Response({"matches": list(rows)})

@api_view(["GET"])
@permission_classes([AllowAny])
def balls(request, match_id):
    since = request.query_params.get("since", "0")
    if not since.isdecimal():
        return Response({"error": ["since must be a number"]}, status=400)
    return Response({"balls": balls_since(match_id, int(since))})

@api_view(["POST"])
@permission_classes([IsAdmin])
def simulate(request, match_id):
    if match_id != "demo":
        return Response({"error": ["Only the demo match can be simulated"]}, status=404)
    return Response(async_to_sync(bowl_and_send)(match_id))