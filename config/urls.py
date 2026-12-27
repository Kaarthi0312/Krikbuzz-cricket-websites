"""
URL configuration for config project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/6.1/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.urls import path
from core import chat,match_views, predictions, views, ai, scorecard, summary

urlpatterns = [
    path("api/health", views.health),
    path("api/auth/signup", views.signup),
    path("api/auth/login", views.login),
    path("api/matches", match_views.matches),
    path("api/matches/<slug:match_id>/balls", match_views.balls),
    path("api/matches/<slug:match_id>/simulate", match_views.simulate),
    path("api/matches/<slug:match_id>/predictions", predictions.predict),
    path("api/matches/<slug:match_id>/leaderboard", predictions.leaderboard),
    path("api/matches/<slug:match_id>/chat", chat.chat),
    path("api/matches/<slug:match_id>/ask", ai.ask),
    path("api/matches/demo/history", scorecard.history),
    path("api/matches/demo/history/<int:cycle>", scorecard.scorecard),
    path("api/matches/demo/summary", summary.summary),
]