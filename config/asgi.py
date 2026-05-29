"""
ASGI configuration for AI Video Platform.
Supports HTTP and future WebSocket connections.
"""

import os
from django.core.asgi import get_asgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

# Standard ASGI application
# To add WebSocket support later, wrap with channels.routing.ProtocolTypeRouter
django_asgi_app = get_asgi_application()

application = django_asgi_app
