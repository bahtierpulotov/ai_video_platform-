"""Authentication App — URL Configuration"""

from django.urls import path
from apps.authentication.views import (
    RegisterView,
    VerifyEmailView,
    ResendOTPView,
    LoginView,
    TokenRefreshViewExtended,
    LogoutView,
    GoogleAuthView,
    PasswordChangeView,
)

app_name = "auth"

urlpatterns = [
    # Registration & email verification
    path("register/", RegisterView.as_view(), name="register"),
    path("verify-email/", VerifyEmailView.as_view(), name="verify-email"),
    path("resend-otp/", ResendOTPView.as_view(), name="resend-otp"),

    # JWT tokens
    path("login/", LoginView.as_view(), name="login"),
    path("token/refresh/", TokenRefreshViewExtended.as_view(), name="token-refresh"),
    path("logout/", LogoutView.as_view(), name="logout"),

    # Google OAuth
    path("google/", GoogleAuthView.as_view(), name="google-auth"),

    # Password
    path("password/change/", PasswordChangeView.as_view(), name="password-change"),
]
