"""Users App — URL Configuration"""

from django.urls import path
from apps.users.views import MeView, ProfileDetailView, DeleteAccountView

app_name = "users"

urlpatterns = [
    path("me/", MeView.as_view(), name="me"),
    path("me/profile/", ProfileDetailView.as_view(), name="profile"),
    path("me/delete/", DeleteAccountView.as_view(), name="delete-account"),
]
