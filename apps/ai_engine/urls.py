"""AI Engine — URL Configuration"""

from django.urls import path
from apps.ai_engine.views import AIProviderStatusView, AIRouterTestView, OCRTestView

app_name = "ai"

urlpatterns = [
    path("providers/", AIProviderStatusView.as_view(), name="provider-status"),
    path("test/", AIRouterTestView.as_view(), name="router-test"),
    path("ocr/test/", OCRTestView.as_view(), name="ocr-test"),  # ← нав
]