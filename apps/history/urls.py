"""History App — URL Configuration"""

from django.urls import path
from apps.history.views import (
    HistoryListView,
    HistoryStatsView,
    SavedResultsView,
    DeleteSavedResultView,
)

app_name = "history"

urlpatterns = [
    path("", HistoryListView.as_view(), name="list"),
    path("stats/", HistoryStatsView.as_view(), name="stats"),
    path("saved/", SavedResultsView.as_view(), name="saved"),
    path("saved/<int:saved_id>/", DeleteSavedResultView.as_view(), name="delete-saved"),
]
