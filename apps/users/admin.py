"""Users App — Admin"""

from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from apps.users.models import User, Profile


class ProfileInline(admin.StackedInline):
    model = Profile
    can_delete = False
    verbose_name_plural = "Profile"
    fk_name = "user"
    fields = ("first_name", "last_name", "avatar_url", "bio", "total_videos_processed", "total_ai_requests")
    readonly_fields = ("total_videos_processed", "total_ai_requests")


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    inlines = (ProfileInline,)
    list_display = ("email", "language", "is_verified", "is_active", "is_staff", "date_joined")
    list_filter = ("is_verified", "is_active", "is_staff", "language")
    search_fields = ("email",)
    ordering = ("-date_joined",)
    readonly_fields = ("id", "date_joined", "last_login")

    fieldsets = (
        (None, {"fields": ("id", "email", "password")}),
        ("Language", {"fields": ("language",)}),
        ("Status", {"fields": ("is_verified", "is_active", "is_oauth_user")}),
        ("Permissions", {"fields": ("is_staff", "is_superuser", "groups", "user_permissions")}),
        ("Dates", {"fields": ("date_joined", "last_login")}),
    )

    add_fieldsets = (
        (None, {
            "classes": ("wide",),
            "fields": ("email", "language", "password1", "password2"),
        }),
    )


@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = ("user", "full_name", "total_videos_processed", "total_ai_requests")
    search_fields = ("user__email", "first_name", "last_name")
    readonly_fields = ("id", "total_videos_processed", "total_ai_requests", "created_at", "updated_at")
