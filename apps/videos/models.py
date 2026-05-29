"""
Videos App — Models
VideoJob tracks the full lifecycle of a video processing request.
"""

import uuid
from django.db import models
from django.conf import settings


class VideoJob(models.Model):
    """
    Represents a single video processing job submitted by a user.
    Tracks platform, status, transcript, and AI results.
    """

    class Platform(models.TextChoices):
        YOUTUBE = "youtube", "YouTube"
        TIKTOK = "tiktok", "TikTok"
        INSTAGRAM = "instagram", "Instagram"
        UNKNOWN = "unknown", "Unknown"

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        DOWNLOADING = "DOWNLOADING", "Downloading"
        PROCESSING = "PROCESSING", "Processing Audio"
        TRANSCRIBING = "TRANSCRIBING", "Transcribing"
        ANALYZING = "ANALYZING", "Analyzing with AI"
        COMPLETED = "COMPLETED", "Completed"
        FAILED = "FAILED", "Failed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="video_jobs",
    )

    # Input
    url = models.URLField(max_length=2048)
    platform = models.CharField(
        max_length=20,
        choices=Platform.choices,
        default=Platform.UNKNOWN,
    )

    # Language (snapshot at time of request — user may change their language later)
    language = models.CharField(max_length=5, default="en")

    # Processing status
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
    )
    celery_task_id = models.CharField(max_length=255, blank=True)

    # Extracted data
    video_title = models.CharField(max_length=512, blank=True)
    video_duration_seconds = models.PositiveIntegerField(null=True, blank=True)
    transcript = models.TextField(blank=True)
    transcript_language = models.CharField(max_length=10, blank=True)

    # Temp file paths (cleaned up after processing)
    temp_video_path = models.CharField(max_length=1024, blank=True)
    temp_audio_path = models.CharField(max_length=1024, blank=True)

    # AI Results
    ai_provider_used = models.CharField(max_length=50, blank=True)
    ai_model_used = models.CharField(max_length=100, blank=True)
    ai_response = models.JSONField(null=True, blank=True)

    # Error tracking
    error_message = models.TextField(blank=True)
    retry_count = models.PositiveSmallIntegerField(default=0)

    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "video_jobs"
        verbose_name = "Video Job"
        verbose_name_plural = "Video Jobs"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["user", "status"]),
            models.Index(fields=["user", "created_at"]),
            models.Index(fields=["celery_task_id"]),
        ]

    def __str__(self):
        return f"VideoJob({self.platform}, {self.status}, {self.user.email})"

    def set_status(self, new_status, save=True):
        """Update status and optionally persist immediately."""
        self.status = new_status
        if save:
            self.save(update_fields=["status", "updated_at"])

    def mark_failed(self, error_message):
        self.status = self.Status.FAILED
        self.error_message = error_message
        self.save(update_fields=["status", "error_message", "updated_at"])

    def mark_completed(self, ai_response, provider, model):
        from django.utils import timezone
        self.status = self.Status.COMPLETED
        self.ai_response = ai_response
        self.ai_provider_used = provider
        self.ai_model_used = model
        self.completed_at = timezone.now()
        self.save(update_fields=[
            "status", "ai_response", "ai_provider_used",
            "ai_model_used", "completed_at", "updated_at",
        ])


class DocumentJob(models.Model):
    """
    Word ё PDF файлро коркард мекунад.
    """

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        PROCESSING = "PROCESSING", "Processing"
        ANALYZING = "ANALYZING", "Analyzing"
        COMPLETED = "COMPLETED", "Completed"
        FAILED = "FAILED", "Failed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="document_jobs",
    )

    # Файл
    file = models.FileField(upload_to="documents/")
    file_name = models.CharField(max_length=512, blank=True)
    file_type = models.CharField(max_length=20, blank=True)  # docx, pdf

    # Забон
    language = models.CharField(max_length=5, default="en")

    # Ҳолат
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
    )

    # Матн ва натиҷа
    extracted_text = models.TextField(blank=True)
    ai_response = models.JSONField(null=True, blank=True)
    ai_provider_used = models.CharField(max_length=50, blank=True)
    ai_model_used = models.CharField(max_length=100, blank=True)

    # Хато
    error_message = models.TextField(blank=True)

    # Вақт
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "document_jobs"
        ordering = ["-created_at"]

    def __str__(self):
        return f"DocumentJob({self.file_name}, {self.status})"

    def mark_failed(self, error):
        self.status = self.Status.FAILED
        self.error_message = error
        self.save(update_fields=["status", "error_message", "updated_at"])

    def mark_completed(self, ai_response, provider, model):
        from django.utils import timezone
        self.status = self.Status.COMPLETED
        self.ai_response = ai_response
        self.ai_provider_used = provider
        self.ai_model_used = model
        self.completed_at = timezone.now()
        self.save(update_fields=[
            "status", "ai_response", "ai_provider_used",
            "ai_model_used", "completed_at", "updated_at",
        ])