"""Core — Custom DRF Permissions"""

from rest_framework.permissions import BasePermission, SAFE_METHODS


class IsOwnerOrAdmin(BasePermission):
    """
    Object-level permission:
    - Admins can access everything.
    - Regular users can only access their own objects.
    The object must have a `user` attribute.
    """

    def has_object_permission(self, request, view, obj):
        if request.user and request.user.is_staff:
            return True
        return hasattr(obj, "user") and obj.user == request.user


class IsVerifiedUser(BasePermission):
    """Only verified users (confirmed email) can access."""

    message = "Your email address has not been verified."

    def has_permission(self, request, view):
        return (
            request.user
            and request.user.is_authenticated
            and request.user.is_verified
        )


class IsReadOnly(BasePermission):
    """Allow read-only access to authenticated users."""

    def has_permission(self, request, view):
        return request.method in SAFE_METHODS
