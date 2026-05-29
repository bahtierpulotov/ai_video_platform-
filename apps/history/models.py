"""
History App — Models
Thin wrapper around VideoJob for the history feed.
"""

from django.db import models
from django.conf import settings


class SavedResult(models.Model):
    """
    Allows users to bookmark / save a completed VideoJob for easy retrieval.
    """

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="saved_results",
    )
    video_job = models.ForeignKey(
        "videos.VideoJob",
        on_delete=models.CASCADE,
        related_name="saved_by",
    )
    note = models.CharField(max_length=255, blank=True)
    saved_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "saved_results"
        unique_together = [("user", "video_job")]
        ordering = ["-saved_at"]
        verbose_name = "Saved Result"

    def __str__(self):
        return f"Saved({self.user.email}, job={self.video_job_id})"
