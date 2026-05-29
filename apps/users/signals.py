"""
Users App — Signals
Auto-creates Profile after User creation.
After Profile creation, triggers welcome email (async via Celery).
"""

import logging
from django.db.models.signals import post_save
from django.dispatch import receiver

from apps.users.models import User, Profile

logger = logging.getLogger(__name__)


@receiver(post_save, sender=User)
def create_user_profile(sender, instance, created, **kwargs):
    """
    Signal: Automatically create a Profile when a new User is created.
    Fires after User.save() when created=True.
    """
    if created:
        profile, profile_created = Profile.objects.get_or_create(user=instance)
        if profile_created:
            logger.info(f"Profile auto-created for user: {instance.email}")


@receiver(post_save, sender=Profile)
def send_welcome_email_on_profile_creation(sender, instance, created, **kwargs):
    """
    Signal: After Profile is created, send async welcome email via Celery.
    Uses import inside function to avoid circular imports.
    """
    if created:
        try:
            # Import here to avoid circular imports at module load time
            from apps.authentication.tasks import send_welcome_email_task

            send_welcome_email_task(
                user_id=str(instance.user.id),
                email=instance.user.email,
                language=instance.user.language,
)
            logger.info(f"Welcome email queued for: {instance.user.email}")
        except Exception as exc:
            # Never let a failed email kill user registration
            logger.error(f"Failed to queue welcome email for {instance.user.email}: {exc}")
