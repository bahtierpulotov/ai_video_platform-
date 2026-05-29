"""Users App — Views"""

import logging
from rest_framework import generics, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from drf_spectacular.utils import extend_schema, OpenApiExample

from apps.users.models import Profile
from apps.users.serializers import (
    UserSerializer,
    UserUpdateSerializer,
    ProfileSerializer,
    ProfileUpdateSerializer,
)
from core.utils.responses import success_response, error_response
from core.permissions.permissions import IsOwnerOrAdmin

logger = logging.getLogger(__name__)


class MeView(APIView):
    """Retrieve or update the authenticated user's information."""

    permission_classes = [IsAuthenticated]

    @extend_schema(
        responses={200: UserSerializer},
        tags=["Users"],
    )
    def get(self, request):
        serializer = UserSerializer(request.user)
        return Response(success_response("User retrieved.", serializer.data))

    @extend_schema(
        request=UserUpdateSerializer,
        responses={200: UserSerializer},
        tags=["Users"],
    )
    def patch(self, request):
        serializer = UserUpdateSerializer(
            request.user, data=request.data, partial=True
        )
        if serializer.is_valid():
            serializer.save()
            full = UserSerializer(request.user)
            return Response(success_response("User updated.", full.data))
        return Response(
            error_response("Validation failed.", serializer.errors),
            status=status.HTTP_400_BAD_REQUEST,
        )


class ProfileDetailView(APIView):
    """Retrieve or update the authenticated user's profile."""

    permission_classes = [IsAuthenticated]

    def _get_profile(self, user):
        profile, _ = Profile.objects.get_or_create(user=user)
        return profile

    @extend_schema(
        responses={200: ProfileSerializer},
        tags=["Users"],
    )
    def get(self, request):
        profile = self._get_profile(request.user)
        serializer = ProfileSerializer(profile)
        return Response(success_response("Profile retrieved.", serializer.data))

    @extend_schema(
        request=ProfileUpdateSerializer,
        responses={200: ProfileSerializer},
        tags=["Users"],
    )
    def patch(self, request):
        profile = self._get_profile(request.user)
        serializer = ProfileUpdateSerializer(profile, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            full = ProfileSerializer(profile)
            return Response(success_response("Profile updated.", full.data))
        return Response(
            error_response("Validation failed.", serializer.errors),
            status=status.HTTP_400_BAD_REQUEST,
        )


class DeleteAccountView(APIView):
    """Permanently delete the authenticated user's account."""

    permission_classes = [IsAuthenticated]

    @extend_schema(
        responses={204: None},
        tags=["Users"],
    )
    def delete(self, request):
        user = request.user
        email = user.email
        user.delete()
        logger.info(f"Account deleted: {email}")
        return Response(
            success_response("Account deleted successfully."),
            status=status.HTTP_204_NO_CONTENT,
        )
