"""Core — Custom Exception Handler"""

import logging
from rest_framework.views import exception_handler
from rest_framework.response import Response
from rest_framework import status

logger = logging.getLogger(__name__)


def custom_exception_handler(exc, context):
    """
    Wraps all DRF exceptions in the standard response envelope.
    Logs unexpected 5xx errors.
    """
    response = exception_handler(exc, context)

    if response is not None:
        # DRF handled the exception — wrap it in our envelope
        error_data = response.data

        # Flatten detail field
        if isinstance(error_data, dict) and "detail" in error_data:
            message = str(error_data["detail"])
            errors = {}
        elif isinstance(error_data, list):
            message = "Validation error."
            errors = {"non_field_errors": error_data}
        else:
            message = "Request failed."
            errors = error_data

        response.data = {
            "success": False,
            "message": message,
            "errors": errors,
        }
        return response

    # Unhandled exception (500)
    logger.exception(f"Unhandled exception in {context.get('view')}: {exc}")
    return Response(
        {
            "success": False,
            "message": "An internal server error occurred.",
            "errors": {},
        },
        status=status.HTTP_500_INTERNAL_SERVER_ERROR,
    )
