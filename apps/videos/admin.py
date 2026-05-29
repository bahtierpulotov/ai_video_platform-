"""Videos App — Admin"""

from django.contrib import admin
from apps.videos.models import VideoJob


@admin.register(VideoJob)
class VideoJobAdmin(admin.ModelAdmin):
    list_display = (
        "id", "user", "platform", "status", "video_title",
        "ai_provider_used", "created_at", "completed_at",
    )
    list_filter = ("status", "platform", "ai_provider_used", "language")
    search_fields = ("user__email", "url", "video_title")
    readonly_fields = (
        "id", "celery_task_id", "transcript", "ai_response",
        "created_at", "updated_at", "completed_at",
    )
    ordering = ("-created_at",)
    date_hierarchy = "created_at"

    fieldsets = (
        ("Request", {"fields": ("id", "user", "url", "platform", "language")}),
        ("Status", {"fields": ("status", "celery_task_id", "retry_count", "error_message")}),
        ("Video Info", {"fields": ("video_title", "video_duration_seconds")}),
        ("Transcript", {"fields": ("transcript", "transcript_language")}),
        ("AI Result", {"fields": ("ai_provider_used", "ai_model_used", "ai_response")}),
        ("Timestamps", {"fields": ("created_at", "updated_at", "completed_at")}),
    )
