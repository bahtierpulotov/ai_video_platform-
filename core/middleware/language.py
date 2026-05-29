"""Core — Language Middleware"""

from django.conf import settings


class LanguageMiddleware:
    """
    Reads X-Language header from request and attaches it to request object.
    Falls back to user's profile language if authenticated, then to DEFAULT_LANGUAGE.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        header_lang = request.headers.get("X-Language", "").lower()
        if header_lang in settings.SUPPORTED_LANGUAGES:
            request.preferred_language = header_lang
        elif (
            hasattr(request, "user")
            and request.user.is_authenticated
            and request.user.language
        ):
            request.preferred_language = request.user.language
        else:
            request.preferred_language = settings.DEFAULT_LANGUAGE

        return self.get_response(request)
