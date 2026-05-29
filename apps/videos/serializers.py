"""Videos App — Serializers"""

from rest_framework import serializers
from django.conf import settings
from apps.videos.models import VideoJob
from core.utils.validators import validate_video_url


class VideoSubmitSerializer(serializers.Serializer):
    """Input serializer for submitting a new video URL."""

    url = serializers.URLField(max_length=2048)

    def validate_url(self, value):
        platform = validate_video_url(value)
        if not platform:
            supported = ", ".join(settings.SUPPORTED_PLATFORMS)
            raise serializers.ValidationError(
                f"Unsupported URL. Supported platforms: {supported}"
            )
        return value


class VideoJobSerializer(serializers.ModelSerializer):
    """Full serializer for VideoJob — used in list and detail views."""

    ai_result = serializers.SerializerMethodField()
    duration_formatted = serializers.SerializerMethodField()

    class Meta:
        model = VideoJob
        fields = [
            "id",
            "url",
            "platform",
            "language",
            "status",
            "video_title",
            "video_duration_seconds",
            "duration_formatted",
            "transcript",
            "ai_provider_used",
            "ai_model_used",
            "ai_result",
            "error_message",
            "celery_task_id",
            "created_at",
            "updated_at",
            "completed_at",
        ]
        read_only_fields = fields

    def get_ai_result(self, obj):
        """Return structured AI response or None."""
        return obj.ai_response

    def get_duration_formatted(self, obj):
        if not obj.video_duration_seconds:
            return None
        seconds = obj.video_duration_seconds
        hours, remainder = divmod(seconds, 3600)
        minutes, secs = divmod(remainder, 60)
        if hours:
            return f"{hours}h {minutes}m {secs}s"
        return f"{minutes}m {secs}s"


class VideoJobStatusSerializer(serializers.ModelSerializer):
    """Lightweight serializer for polling job status."""

    class Meta:
        model = VideoJob
        fields = ["id", "status", "error_message", "updated_at"]
        read_only_fields = fields


class VideoJobListSerializer(serializers.ModelSerializer):
    class Meta:
        model = VideoJob
        fields = [
            "id",
            "url",
            "platform",
            "status",
            "video_title",
            "ai_provider_used",
            "created_at",
            "completed_at",
        ]
        read_only_fields = fields
