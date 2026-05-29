"""Authentication App — Admin"""

from django.contrib import admin
from apps.authentication.models import OTP


@admin.register(OTP)
class OTPAdmin(admin.ModelAdmin):
    list_display = ("user", "otp_type", "is_used", "is_expired", "created_at", "expires_at")
    list_filter = ("otp_type", "is_used")
    search_fields = ("user__email",)
    readonly_fields = ("id", "code", "created_at")
    ordering = ("-created_at",)
