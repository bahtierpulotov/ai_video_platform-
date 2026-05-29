"""
Core — Standard API Response Helpers
All API responses follow the same envelope format.

Success: { "success": true,  "message": "...", "data": {...} }
Error:   { "success": false, "message": "...", "errors": {...} }
"""


def success_response(message: str = "OK", data=None) -> dict:
    """Build a standard success response envelope."""
    return {
        "success": True,
        "message": message,
        "data": data if data is not None else {},
    }


def error_response(message: str = "Error", errors=None) -> dict:
    """Build a standard error response envelope."""
    return {
        "success": False,
        "message": message,
        "errors": errors if errors is not None else {},
    }


def paginated_response(message: str, data: list, pagination_meta: dict) -> dict:
    """Build a paginated success response envelope."""
    return {
        "success": True,
        "message": message,
        "data": data,
        "pagination": pagination_meta,
    }
