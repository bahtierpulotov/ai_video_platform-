import logging
from django.conf import settings
from django.utils import timezone
from rest_framework import status
from rest_framework.permissions import IsAuthenticated, AllowAny
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView
from rest_framework_simplejwt.exceptions import TokenError
from drf_spectacular.utils import extend_schema, OpenApiResponse

from apps.authentication.models import OTP
from apps.authentication.serializers import (
    RegisterSerializer,
    CustomTokenObtainPairSerializer,
    OTPVerifySerializer,
    ResendOTPSerializer,
    PasswordChangeSerializer,
    GoogleAuthSerializer,
    LogoutSerializer,
)
from apps.users.models import User
from apps.users.serializers import UserSerializer
from apps.authentication.tasks import send_otp_email_task
from core.utils.responses import success_response, error_response
from core.utils.google_auth import verify_google_token

logger = logging.getLogger(__name__)


class AuthRateThrottle(AnonRateThrottle):
    rate = "1000/minute"
    scope = "auth"


# ─────────────────────────────────────────────
# REGISTRATION
# ─────────────────────────────────────────────
class RegisterView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = []

    @extend_schema(
        request=RegisterSerializer,
        responses={
            201: OpenApiResponse(description="User created. OTP sent to email."),
            400: OpenApiResponse(description="Validation error"),
        },
        tags=["Authentication"],
    )
    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(
                error_response("Registration failed.", serializer.errors),
                status=status.HTTP_400_BAD_REQUEST,
            )

        user = serializer.save()

        # Create and send OTP asynchronously
        otp = OTP.objects.create(user=user, otp_type=OTP.OTPType.EMAIL_VERIFY)
        send_otp_email_task(
    user_id=str(user.id),
    email=user.email,
    otp_code=otp.code,
    language=user.language,
    otp_type="email_verify",
)

        logger.info(f"New user registered: {user.email}")
        return Response(
            success_response(
                "Registration successful. Please check your email for the verification code.",
                {"email": user.email},
            ),
            status=status.HTTP_201_CREATED,
        )


# ─────────────────────────────────────────────
# EMAIL VERIFICATION
# ─────────────────────────────────────────────
class VerifyEmailView(APIView):
    """Verify email with 6-digit OTP code."""

    permission_classes = [AllowAny]
    throttle_classes = [AuthRateThrottle]

    @extend_schema(
        request=OTPVerifySerializer,
        responses={
            200: OpenApiResponse(description="Email verified successfully"),
            400: OpenApiResponse(description="Invalid or expired OTP"),
        },
        tags=["Authentication"],
    )
    def post(self, request):
        serializer = OTPVerifySerializer(data=request.data)
        if not serializer.is_valid():
            return Response(
                error_response("Validation error.", serializer.errors),
                status=status.HTTP_400_BAD_REQUEST,
            )

        email = serializer.validated_data["email"]
        code = serializer.validated_data["code"]

        try:
            user = User.objects.get(email=email)
        except User.DoesNotExist:
            return Response(
                error_response("No account found with this email."),
                status=status.HTTP_404_NOT_FOUND,
            )

        if user.is_verified:
            return Response(
                success_response("Email is already verified."),
                status=status.HTTP_200_OK,
            )

        otp = (
            OTP.objects.filter(
                user=user,
                otp_type=OTP.OTPType.EMAIL_VERIFY,
                is_used=False,
                code=code,
            )
            .order_by("-created_at")
            .first()
        )

        if not otp:
            return Response(
                error_response("Invalid verification code."),
                status=status.HTTP_400_BAD_REQUEST,
            )

        if otp.is_expired:
            return Response(
                error_response("Verification code has expired. Please request a new one."),
                status=status.HTTP_400_BAD_REQUEST,
            )

        # Mark OTP used and verify user
        otp.mark_used()
        user.is_verified = True
        user.save(update_fields=["is_verified"])

        logger.info(f"Email verified: {user.email}")
        return Response(
            success_response("Email verified successfully. You can now log in.")
        )


# ─────────────────────────────────────────────
# RESEND OTP
# ─────────────────────────────────────────────
class ResendOTPView(APIView):
    """Resend email verification OTP."""

    permission_classes = [AllowAny]
    throttle_classes = [AuthRateThrottle]

    @extend_schema(
        request=ResendOTPSerializer,
        tags=["Authentication"],
    )
    def post(self, request):
        serializer = ResendOTPSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(
                error_response("Validation error.", serializer.errors),
                status=status.HTTP_400_BAD_REQUEST,
            )

        email = serializer.validated_data["email"]

        try:
            user = User.objects.get(email=email)
        except User.DoesNotExist:
            # Return success to prevent email enumeration
            return Response(success_response("If that email exists, a new code has been sent."))

        if user.is_verified:
            return Response(
                error_response("This email is already verified."),
                status=status.HTTP_400_BAD_REQUEST,
            )

        # Invalidate old OTPs
        OTP.objects.filter(
            user=user,
            otp_type=OTP.OTPType.EMAIL_VERIFY,
            is_used=False,
        ).update(is_used=True)

        # Create new OTP
        otp = OTP.objects.create(user=user, otp_type=OTP.OTPType.EMAIL_VERIFY)
        send_otp_email_task(
            user_id=str(user.id),
            email=user.email,
            otp_code=otp.code,
            language=user.language,
            otp_type="email_verify",
        )

        return Response(success_response("A new verification code has been sent to your email."))


# ─────────────────────────────────────────────
# JWT LOGIN / REFRESH / LOGOUT
# ─────────────────────────────────────────────
class LoginView(TokenObtainPairView):
    """Login with email + password. Returns JWT access + refresh tokens."""

    serializer_class = CustomTokenObtainPairSerializer
    throttle_classes = [AuthRateThrottle]

    @extend_schema(
        tags=["Authentication"],
    )
    def post(self, request, *args, **kwargs):
        response = super().post(request, *args, **kwargs)
        if response.status_code == 200:
            return Response(
                success_response("Login successful.", response.data),
                status=status.HTTP_200_OK,
            )
        return response


class TokenRefreshViewExtended(TokenRefreshView):
    """Refresh JWT access token using refresh token."""

    @extend_schema(
        tags=["Authentication"],
    )
    def post(self, request, *args, **kwargs):
        response = super().post(request, *args, **kwargs)
        if response.status_code == 200:
            return Response(
                success_response("Token refreshed.", response.data),
                status=status.HTTP_200_OK,
            )
        return response


class LogoutView(APIView):
    """Blacklist refresh token to log out."""

    permission_classes = [IsAuthenticated]

    @extend_schema(
        request=LogoutSerializer,
        tags=["Authentication"],
    )
    def post(self, request):
        serializer = LogoutSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(
                error_response("Validation error.", serializer.errors),
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            token = RefreshToken(serializer.validated_data["refresh"])
            token.blacklist()
            logger.info(f"User logged out: {request.user.email}")
            return Response(success_response("Logged out successfully."))
        except TokenError as e:
            return Response(
                error_response(str(e)),
                status=status.HTTP_400_BAD_REQUEST,
            )


# ─────────────────────────────────────────────
# GOOGLE OAUTH
# ─────────────────────────────────────────────
class GoogleAuthView(APIView):
    """
    Authenticate via Google ID token.
    Creates a new user if one doesn't exist, then returns JWT tokens.
    """

    permission_classes = [AllowAny]
    throttle_classes = [AuthRateThrottle]

    @extend_schema(
        request=GoogleAuthSerializer,
        tags=["Authentication"],
    )
    def post(self, request):
        serializer = GoogleAuthSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(
                error_response("Validation error.", serializer.errors),
                status=status.HTTP_400_BAD_REQUEST,
            )

        google_token = serializer.validated_data["token"]
        preferred_language = serializer.validated_data.get(
            "language", settings.DEFAULT_LANGUAGE
        )

        # Verify Google token
        google_user_info = verify_google_token(google_token)
        if not google_user_info:
            return Response(
                error_response("Invalid or expired Google token."),
                status=status.HTTP_401_UNAUTHORIZED,
            )

        email = google_user_info.get("email")
        if not email:
            return Response(
                error_response("Could not retrieve email from Google account."),
                status=status.HTTP_400_BAD_REQUEST,
            )

        # Get or create user
        user, created = User.objects.get_or_create(
            email=email,
            defaults={
                "is_verified": True,
                "is_oauth_user": True,
                "language": preferred_language,
            },
        )

        if created:
            # Set unusable password for OAuth users
            user.set_unusable_password()
            user.save()
            logger.info(f"New Google OAuth user created: {email}")

        # Issue JWT tokens
        refresh = RefreshToken.for_user(user)
        tokens = {
            "access": str(refresh.access_token),
            "refresh": str(refresh),
        }

        return Response(
            success_response(
                "Google authentication successful.",
                {
                    "tokens": tokens,
                    "user": UserSerializer(user).data,
                    "created": created,
                },
            ),
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )


# ─────────────────────────────────────────────
# PASSWORD CHANGE
# ─────────────────────────────────────────────
class PasswordChangeView(APIView):
    """Change password for authenticated users."""

    permission_classes = [IsAuthenticated]

    @extend_schema(
        request=PasswordChangeSerializer,
        tags=["Authentication"],
    )
    def post(self, request):
        serializer = PasswordChangeSerializer(
            data=request.data, context={"request": request}
        )
        if not serializer.is_valid():
            return Response(
                error_response("Validation error.", serializer.errors),
                status=status.HTTP_400_BAD_REQUEST,
            )

        user = request.user
        user.set_password(serializer.validated_data["new_password"])
        user.save(update_fields=["password"])

        logger.info(f"Password changed for: {user.email}")
        return Response(
            success_response(
                "Password changed successfully. Please log in again with your new password."
            )
        )
