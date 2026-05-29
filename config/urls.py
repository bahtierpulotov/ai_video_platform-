"""
AI Video Platform — Root URL Configuration
"""

from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from drf_spectacular.views import (
    SpectacularAPIView,
    SpectacularSwaggerView,
    SpectacularRedocView,
)

# ─── API v1 Patterns ────────────────────────
api_v1_urlpatterns = [
    path("auth/", include("apps.authentication.urls", namespace="auth")),
    path("users/", include("apps.users.urls", namespace="users")),
    path("videos/", include("apps.videos.urls", namespace="videos")),
    path("ai/", include("apps.ai_engine.urls", namespace="ai")),
    path("history/", include("apps.history.urls", namespace="history")),
]

# ─── Swagger / Schema ───────────────────────
schema_urlpatterns = [
    path("schema/", SpectacularAPIView.as_view(), name="schema"),
    path("docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="swagger-ui"),
    path("redoc/", SpectacularRedocView.as_view(url_name="schema"), name="redoc"),
]

urlpatterns = [
    # Admin
    path("admin/", admin.site.urls),

    # Social Auth (Google OAuth callback)
    path("social-auth/", include("social_django.urls", namespace="social")),

    # API v1
    path("api/v1/", include((api_v1_urlpatterns, "api_v1"))),

    # API Docs
    path("api/v1/", include(schema_urlpatterns)),
]

# Serve media files in development
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
