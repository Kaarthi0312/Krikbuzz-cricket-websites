from django.contrib.auth import authenticate
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import IntegrityError
from rest_framework.authtoken.models import Token
from rest_framework.decorators import api_view, authentication_classes, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from .models import User

def session(user, status=200):
    token, _ = Token.objects.get_or_create(user=user)
    data = {"id": user.id, "email": user.email, "name": user.name, "role": user.role}
    return Response({"token": token.key, "user": data}, status=status)

@api_view(["GET"])
@authentication_classes([])
@permission_classes([AllowAny])
def health(request):
    return Response({"status": "ok"})

@api_view(["POST"])
@authentication_classes([])
@permission_classes([AllowAny])
def signup(request):
    email, password, name = (str(request.data.get(k, "")).strip() for k in ("email", "password", "name"))
    try:
        validate_email(email)
        validate_password(password)
        if not name:
            raise ValidationError("Name is required")
        user = User.objects.create_user(email, password, name=name[:80])
    except ValidationError as e:
        return Response({"error": e.messages}, status=400)
    except IntegrityError:
        return Response({"error": ["Email already registered"]}, status=409)
    return session(user, 201)

@api_view(["POST"])
@authentication_classes([])
@permission_classes([AllowAny])
def login(request):
    user = authenticate(email=str(request.data.get("email", "")).lower(), password=request.data.get("password"))
    return session(user) if user else Response({"error": ["Wrong email or password"]}, status=401)