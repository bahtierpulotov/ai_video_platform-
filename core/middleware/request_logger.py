"""Core — Request Logger Middleware"""

import time
import logging

logger = logging.getLogger(__name__)


class RequestLoggerMiddleware:
    """
    Logs every API request with method, path, status code, and duration.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        start = time.monotonic()
        response = self.get_response(request)
        duration_ms = (time.monotonic() - start) * 1000

        user = (
            request.user.email
            if hasattr(request, "user") and request.user.is_authenticated
            else "anonymous"
        )

        logger.info(
            f"{request.method} {request.path} → {response.status_code} "
            f"({duration_ms:.1f}ms) [{user}]"
        )
        return response
