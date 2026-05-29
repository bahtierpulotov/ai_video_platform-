"""
Celery application for AI Video Platform.
Handles all async background tasks.
"""

import os
from celery import Celery
from celery.utils.log import get_task_logger

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

app = Celery("ai_video_platform")

# Load config from Django settings, using the CELERY_ namespace
app.config_from_object("django.conf:settings", namespace="CELERY")

# Auto-discover tasks in all installed apps
app.autodiscover_tasks()

logger = get_task_logger(__name__)


@app.task(bind=True, ignore_result=True)
def debug_task(self):
    """Debug task for testing Celery connectivity."""
    logger.info(f"Request: {self.request!r}")
    print(f"Request: {self.request!r}")


# ─── Periodic Tasks (Beat) ──────────────────
app.conf.beat_schedule = {
    # Clean up expired OTPs every hour
    "cleanup-expired-otps": {
        "task": "apps.authentication.tasks.cleanup_expired_otps",
        "schedule": 3600.0,
    },
    # Clean up old temp video files every 6 hours
    "cleanup-temp-videos": {
        "task": "apps.videos.tasks.cleanup_temp_files",
        "schedule": 21600.0,
    },
}
