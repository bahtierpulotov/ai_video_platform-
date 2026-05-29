"""Videos App — URL Configuration"""

from django.urls import path
from apps.videos.views import (
    VideoSubmitView,
    VideoJobDetailView,
    VideoJobStatusView,
    VideoJobListView,
    VideoJobDeleteView,
    DocumentSubmitView,
    DocumentJobDetailView,
    DocumentJobStatusView,
)

app_name = "videos"

urlpatterns = [
    path("submit/", VideoSubmitView.as_view(), name="submit"),
    path("", VideoJobListView.as_view(), name="list"),
    path("<uuid:job_id>/", VideoJobDetailView.as_view(), name="detail"),
    path("<uuid:job_id>/status/", VideoJobStatusView.as_view(), name="status"),
    path("<uuid:job_id>/delete/", VideoJobDeleteView.as_view(), name="delete"),
    path("document/submit/", DocumentSubmitView.as_view(), name="document_submit"),
    path("document/<uuid:job_id>/", DocumentJobDetailView.as_view(), name="document_detail"),
    path("document/<uuid:job_id>/status/", DocumentJobStatusView.as_view(), name="document_status"),
]
