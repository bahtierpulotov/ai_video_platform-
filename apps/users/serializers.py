"""Users App — Serializers"""

from rest_framework import serializers
from apps.users.models import User, Profile


class ProfileSerializer(serializers.ModelSerializer):
    full_name = serializers.ReadOnlyField()

    class Meta:
        model = Profile
        fields = [
            "id",
            "first_name",
            "last_name",
            "full_name",
            "avatar_url",
            "bio",
            "total_videos_processed",
            "total_ai_requests",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "total_videos_processed",
            "total_ai_requests",
            "created_at",
            "updated_at",
        ]


class UserSerializer(serializers.ModelSerializer):
    profile = ProfileSerializer(read_only=True)
    language_display = serializers.ReadOnlyField()

    class Meta:
        model = User
        fields = [
            "id",
            "email",
            "language",
            "language_display",
            "is_verified",
            "is_oauth_user",
            "date_joined",
            "last_login",
            "profile",
        ]
        read_only_fields = [
            "id",
            "is_verified",
            "is_oauth_user",
            "date_joined",
            "last_login",
        ]


class UserUpdateSerializer(serializers.ModelSerializer):
    """For updating user-editable fields."""

    class Meta:
        model = User
        fields = ["language"]

    def validate_language(self, value):
        from django.conf import settings
        if value not in settings.SUPPORTED_LANGUAGES:
            raise serializers.ValidationError(
                f"Unsupported language. Choose from: {list(settings.SUPPORTED_LANGUAGES.keys())}"
            )
        return value


class ProfileUpdateSerializer(serializers.ModelSerializer):
    """For updating profile fields."""

    class Meta:
        model = Profile
        fields = ["first_name", "last_name", "avatar_url", "bio"]

    def validate_bio(self, value):
        if len(value) > 500:
            raise serializers.ValidationError("Bio must not exceed 500 characters.")
        return value
