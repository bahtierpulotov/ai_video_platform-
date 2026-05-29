"""
Authentication App — Models
OTP model for email verification.
"""

import uuid
import random
import string
from django.db import models
from django.utils import timezone
from django.conf import settings


class OTP(models.Model):
    """
    One-Time Password for email verification.
    Stored in DB and also cached in Redis for fast lookup.
    """

    class OTPType(models.TextChoices):
        EMAIL_VERIFY = "email_verify", "Email Verification"
        PASSWORD_RESET = "password_reset", "Password Reset"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="otps",
    )
    code = models.CharField(max_length=6)
    otp_type = models.CharField(
        max_length=20,
        choices=OTPType.choices,
        default=OTPType.EMAIL_VERIFY,
    )
    is_used = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()

    class Meta:
        db_table = "otps"
        verbose_name = "OTP"
        verbose_name_plural = "OTPs"
        indexes = [
            models.Index(fields=["user", "otp_type", "is_used"]),
        ]

    def __str__(self):
        return f"OTP({self.user.email}, {self.otp_type}, used={self.is_used})"

    def save(self, *args, **kwargs):
        if not self.code:
            self.code = self._generate_code()
        if not self.expires_at:
            self.expires_at = timezone.now() + timezone.timedelta(
                minutes=settings.OTP_EXPIRY_MINUTES
            )
        super().save(*args, **kwargs)

    @staticmethod
    def _generate_code():
        return "".join(random.choices(string.digits, k=6))

    @property
    def is_expired(self):
        return timezone.now() > self.expires_at

    @property
    def is_valid(self):
        return not self.is_used and not self.is_expired

    def mark_used(self):
        self.is_used = True
        self.save(update_fields=["is_used"])
