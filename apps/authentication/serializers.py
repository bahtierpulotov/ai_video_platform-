"""
Authentication App — Serializers
Registration, login, OTP verification, token refresh.
"""

from django.conf import settings
from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
from apps.users.models import User


# ─────────────────────────────────────────────
# REGISTRATION
# ─────────────────────────────────────────────
class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, min_length=8)
    password_confirm = serializers.CharField(write_only=True)

    class Meta:
        model = User
        fields = ["email", "password", "password_confirm", "language"]

    def validate_language(self, value):
        if value not in settings.SUPPORTED_LANGUAGES:
            raise serializers.ValidationError(
                f"Unsupported language. Valid options: {list(settings.SUPPORTED_LANGUAGES.keys())}"
            )
        return value

    def validate(self, data):
        if data["password"] != data["password_confirm"]:
            raise serializers.ValidationError({"password_confirm": "Passwords do not match."})
        return data

    def create(self, validated_data):
        validated_data.pop("password_confirm")
        user = User.objects.create_user(**validated_data)
        return user


# ─────────────────────────────────────────────
# CUSTOM JWT TOKEN
# ─────────────────────────────────────────────
class CustomTokenObtainPairSerializer(TokenObtainPairSerializer):
    """Extends JWT payload with user_id, email, and language."""

    @classmethod
    def get_token(cls, user):
        token = super().get_token(user)
        token["email"] = user.email
        token["language"] = user.language
        token["is_verified"] = user.is_verified
        return token

    def validate(self, attrs):
        data = super().validate(attrs)
        user = self.user

        # Block unverified users from logging in
        if not user.is_verified:
            raise serializers.ValidationError(
                {"email": "Please verify your email address before logging in."}
            )

        data["user"] = {
            "id": str(user.id),
            "email": user.email,
            "language": user.language,
            "is_verified": user.is_verified,
        }
        return data


# ─────────────────────────────────────────────
# OTP
# ─────────────────────────────────────────────
class OTPVerifySerializer(serializers.Serializer):
    email = serializers.EmailField()
    code = serializers.CharField(min_length=6, max_length=6)


class ResendOTPSerializer(serializers.Serializer):
    email = serializers.EmailField()


# ─────────────────────────────────────────────
# PASSWORD CHANGE
# ─────────────────────────────────────────────
class PasswordChangeSerializer(serializers.Serializer):
    old_password = serializers.CharField(write_only=True)
    new_password = serializers.CharField(write_only=True, min_length=8)
    new_password_confirm = serializers.CharField(write_only=True)

    def validate(self, data):
        if data["new_password"] != data["new_password_confirm"]:
            raise serializers.ValidationError(
                {"new_password_confirm": "New passwords do not match."}
            )
        return data

    def validate_old_password(self, value):
        user = self.context["request"].user
        if not user.check_password(value):
            raise serializers.ValidationError("Current password is incorrect.")
        return value


# ─────────────────────────────────────────────
# GOOGLE OAuth
# ─────────────────────────────────────────────
class GoogleAuthSerializer(serializers.Serializer):
    """Accepts Google ID token from frontend."""
    token = serializers.CharField()
    language = serializers.ChoiceField(
        choices=list(settings.SUPPORTED_LANGUAGES.keys()),
        default=settings.DEFAULT_LANGUAGE,
        required=False,
    )


# ─────────────────────────────────────────────
# LOGOUT
# ─────────────────────────────────────────────
class LogoutSerializer(serializers.Serializer):
    refresh = serializers.CharField()
