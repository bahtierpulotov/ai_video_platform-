"""History App — Views"""

import logging
from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework import status
from drf_spectacular.utils import extend_schema, OpenApiParameter

from apps.videos.models import VideoJob, DocumentJob
from apps.videos.serializers import VideoJobListSerializer
from apps.history.models import SavedResult
from core.utils.responses import success_response, error_response
from core.utils.pagination import StandardResultsPagination

logger = logging.getLogger(__name__)


class HistoryListView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        parameters=[
            OpenApiParameter("status", str, description="Filter: PENDING|COMPLETED|FAILED"),
            OpenApiParameter("platform", str, description="Filter: youtube|tiktok|instagram|document"),
        ],
        tags=["History"],
    )
    def get(self, request):
        status_filter = request.query_params.get("status", "").upper()
        platform_filter = request.query_params.get("platform", "").lower()

        # ── VideoJob ──────────────────────────────────────────────────
        video_qs = VideoJob.objects.filter(user=request.user)
        if status_filter:
            video_qs = video_qs.filter(status=status_filter)
        if platform_filter == "document":
            video_qs = video_qs.none()
        elif platform_filter:
            video_qs = video_qs.filter(platform=platform_filter)

        # ── DocumentJob ───────────────────────────────────────────────
        doc_qs = DocumentJob.objects.filter(user=request.user)
        if status_filter:
            doc_qs = doc_qs.filter(status=status_filter)
        if platform_filter and platform_filter != "document":
            doc_qs = doc_qs.none()

        # ── Serialize ─────────────────────────────────────────────────
        video_list = list(VideoJobListSerializer(video_qs, many=True).data)

        doc_list = []
        for d in doc_qs:
            doc_list.append({
                "id": str(d.id),
                "url": d.file_name,
                "platform": "document",
                "language": d.language,
                "status": d.status,
                "video_title": d.file_name,
                "video_duration_seconds": None,
                "duration_formatted": None,
                "transcript": None,
                "ai_provider_used": d.ai_provider_used,
                "ai_model_used": None,
                "ai_result": d.ai_response,
                "error_message": d.error_message,
                "created_at": str(d.created_at),
                "completed_at": str(d.completed_at) if d.completed_at else None,
            })

        # ── Merge ва sort ─────────────────────────────────────────────
        combined = sorted(
            video_list + doc_list,
            key=lambda x: str(x.get("created_at", "")),
            reverse=True,
        )

        return Response(success_response("History retrieved.", combined))


class HistoryStatsView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(tags=["History"])
    def get(self, request):
        user = request.user
        v_qs = VideoJob.objects.filter(user=user)
        d_qs = DocumentJob.objects.filter(user=user)

        stats = {
            "total_jobs": v_qs.count() + d_qs.count(),
            "completed": (
                v_qs.filter(status=VideoJob.Status.COMPLETED).count()
                + d_qs.filter(status=DocumentJob.Status.COMPLETED).count()
            ),
            "failed": (
                v_qs.filter(status=VideoJob.Status.FAILED).count()
                + d_qs.filter(status=DocumentJob.Status.FAILED).count()
            ),
            "pending_or_processing": (
                v_qs.exclude(status__in=[VideoJob.Status.COMPLETED, VideoJob.Status.FAILED]).count()
                + d_qs.exclude(status__in=[DocumentJob.Status.COMPLETED, DocumentJob.Status.FAILED]).count()
            ),
            "by_platform": {
                "youtube": v_qs.filter(platform="youtube").count(),
                "tiktok": v_qs.filter(platform="tiktok").count(),
                "instagram": v_qs.filter(platform="instagram").count(),
                "document": d_qs.count(),
            },
            "by_ai_provider": {},
        }

        from django.db.models import Count
        for entry in (
            v_qs.filter(status=VideoJob.Status.COMPLETED)
            .values("ai_provider_used")
            .annotate(count=Count("id"))
        ):
            if entry["ai_provider_used"]:
                stats["by_ai_provider"][entry["ai_provider_used"]] = entry["count"]

        return Response(success_response("User stats.", stats))


class SavedResultsView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(tags=["History"])
    def get(self, request):
        saved = SavedResult.objects.filter(user=request.user).select_related("video_job")
        paginator = StandardResultsPagination()
        page = paginator.paginate_queryset(saved, request)
        data = [
            {
                "saved_id": str(s.id),
                "note": s.note,
                "saved_at": s.saved_at,
                "job": VideoJobListSerializer(s.video_job).data,
            }
            for s in page
        ]
        return paginator.get_paginated_response(data)

    @extend_schema(tags=["History"])
    def post(self, request):
        job_id = request.data.get("job_id")
        note = request.data.get("note", "")

        if not job_id:
            return Response(error_response("job_id is required."), status=status.HTTP_400_BAD_REQUEST)

        try:
            job = VideoJob.objects.get(id=job_id, user=request.user)
        except VideoJob.DoesNotExist:
            return Response(error_response("Job not found."), status=status.HTTP_404_NOT_FOUND)

        if job.status != VideoJob.Status.COMPLETED:
            return Response(error_response("Only completed jobs can be saved."), status=status.HTTP_400_BAD_REQUEST)

        saved, created = SavedResult.objects.get_or_create(
            user=request.user, video_job=job, defaults={"note": note}
        )
        if not created:
            return Response(error_response("Already saved."), status=status.HTTP_409_CONFLICT)

        return Response(
            success_response("Result saved.", {"saved_id": str(saved.id)}),
            status=status.HTTP_201_CREATED,
        )


class DeleteSavedResultView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(tags=["History"])
    def delete(self, request, saved_id):
        try:
            saved = SavedResult.objects.get(id=saved_id, user=request.user)
            saved.delete()
            return Response(success_response("Saved result removed."), status=status.HTTP_204_NO_CONTENT)
        except SavedResult.DoesNotExist:
            return Response(error_response("Not found."), status=status.HTTP_404_NOT_FOUND)