"""
ASGI config for config project.

It exposes the ASGI callable as a module-level variable named ``application``.

For more information on this file, see
https://docs.djangoproject.com/en/6.1/howto/deployment/asgi/
"""

import asyncio
import os
from django.core.asgi import get_asgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django_app = get_asgi_application()

from channels.routing import ProtocolTypeRouter, URLRouter
from django.urls import path
from core.consumers import MatchConsumer
from core.simulator import run_forever

router = ProtocolTypeRouter({
    "http": django_app,
    "websocket": URLRouter([path("ws", MatchConsumer.as_asgi())]),
})
simulator_task = None

async def application(scope, receive, send):
    global simulator_task
    if simulator_task is None:  # starts on the first request; run ONE worker only
        simulator_task = asyncio.create_task(run_forever())
    await router(scope, receive, send)