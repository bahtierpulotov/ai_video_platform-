"""Videos App — Views"""

from concurrent.futures import thread
import logging
import threading
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.throttling import UserRateThrottle
from drf_spectacular.utils import extend_schema, OpenApiParameter, OpenApiResponse

from apps.videos.models import VideoJob
from apps.videos.serializers import (
    VideoSubmitSerializer,
    VideoJobSerializer,
    VideoJobStatusSerializer,
    VideoJobListSerializer,
)
from apps.videos.tasks import process_video_pipeline
from core.utils.responses import success_response, error_response
from core.utils.validators import detect_platform
from core.permissions.permissions import IsOwnerOrAdmin
from core.utils.pagination import StandardResultsPagination

logger = logging.getLogger(__name__)


class VideoProcessRateThrottle(UserRateThrottle):
    scope = "video_processing"

class VideoSubmitView(APIView):
    """Submit a video URL for async AI processing."""

    permission_classes = [IsAuthenticated]
    throttle_classes = [VideoProcessRateThrottle]

    @extend_schema(
        summary="Submit video URL for processing",
        request=VideoSubmitSerializer,
        responses={
            202: OpenApiResponse(description="Job accepted, processing started"),
            400: OpenApiResponse(description="Invalid URL or platform"),
        },
        tags=["Videos"],
    )
    def post(self, request):
        serializer = VideoSubmitSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(
                error_response("Invalid input.", serializer.errors),
                status=status.HTTP_400_BAD_REQUEST,
            )

        url = serializer.validated_data["url"]
        platform = detect_platform(url)

        # Job сохта мешавад
        job = VideoJob.objects.create(
            user=request.user,
            url=url,
            platform=platform,
            language=request.user.language,
            status=VideoJob.Status.PENDING,
        )

        # Threading тавассути худкор коркард
        import threading
        from apps.videos.tasks import process_video_pipeline

        def run_pipeline():
            process_video_pipeline(str(job.id))

        thread = threading.Thread(target=run_pipeline, daemon=True)
        thread.start()

        job.celery_task_id = "direct-thread"
        job.save(update_fields=["celery_task_id"])

        logger.info(f"Video job {job.id} started in thread for {request.user.email}")

        return Response(
            success_response(
                "Video submitted. Processing has started.",
                {
                    "job_id": str(job.id),
                    "celery_task_id": "direct-thread",
                    "status": job.status,
                    "platform": platform,
                },
            ),
            status=status.HTTP_202_ACCEPTED,
        )

class VideoJobDetailView(APIView):

    permission_classes = [IsAuthenticated, IsOwnerOrAdmin]

    @extend_schema(
        responses={200: VideoJobSerializer},
        tags=["Videos"],
    )
    def get(self, request, job_id):
        try:
            job = VideoJob.objects.select_related("user").get(
                id=job_id, user=request.user
            )
        except VideoJob.DoesNotExist:
            return Response(
                error_response("Video job not found."),
                status=status.HTTP_404_NOT_FOUND,
            )

        serializer = VideoJobSerializer(job)
        return Response(success_response("Job retrieved.", serializer.data))


class VideoJobStatusView(APIView):

    permission_classes = [IsAuthenticated]

    @extend_schema(
        responses={200: VideoJobStatusSerializer},
        tags=["Videos"],
    )
    def get(self, request, job_id):
        try:
            job = VideoJob.objects.only(
                "id", "status", "error_message", "updated_at"
            ).get(id=job_id, user=request.user)
        except VideoJob.DoesNotExist:
            return Response(
                error_response("Video job not found."),
                status=status.HTTP_404_NOT_FOUND,
            )

        serializer = VideoJobStatusSerializer(job)
        return Response(success_response("Status retrieved.", serializer.data))


class VideoJobListView(APIView):

    permission_classes = [IsAuthenticated]

    @extend_schema(
        parameters=[
            OpenApiParameter("status", str, description="Filter by status"),
            OpenApiParameter("platform", str, description="Filter by platform"),
        ],
        responses={200: VideoJobListSerializer(many=True)},
        tags=["Videos"],
    )
    def get(self, request):
        qs = VideoJob.objects.filter(user=request.user)

        status_filter = request.query_params.get("status")
        if status_filter:
            qs = qs.filter(status=status_filter.upper())

        platform_filter = request.query_params.get("platform")
        if platform_filter:
            qs = qs.filter(platform=platform_filter.lower())

        paginator = StandardResultsPagination()
        page = paginator.paginate_queryset(qs, request)
        serializer = VideoJobListSerializer(page, many=True)
        return paginator.get_paginated_response(serializer.data)


class VideoJobDeleteView(APIView):

    permission_classes = [IsAuthenticated]

    @extend_schema(
        responses={204: None},
        tags=["Videos"],
    )
    def delete(self, request, job_id):
        try:
            job = VideoJob.objects.get(id=job_id, user=request.user)
        except VideoJob.DoesNotExist:
            return Response(
                error_response("Video job not found."),
                status=status.HTTP_404_NOT_FOUND,
            )

        job.delete()
        return Response(
            success_response("Video job deleted."),
            status=status.HTTP_204_NO_CONTENT,
        )


class DocumentSubmitView(APIView):
    """Word (.docx), PDF (.pdf), ё расм (.jpg, .png) файлро қабул мекунад ва AI тафсир медиҳад."""

    permission_classes = [IsAuthenticated]

    @extend_schema(
        summary="Submit document or image for AI analysis",
        tags=["Videos"],
        request={
            "multipart/form-data": {
                "type": "object",
                "properties": {
                    "file": {
                        "type": "string",
                        "format": "binary",
                        "description": "Word (.docx), PDF (.pdf), ё расм (.jpg, .png, .webp)",
                    }
                },
                "required": ["file"],
            }
        },
    )
    def post(self, request):
        file = request.FILES.get("file")

        if not file:
            return Response(
                error_response("Файл фиристода нашуд."),
                status=status.HTTP_400_BAD_REQUEST,
            )

        # Навъи файлро тафтиш кунед
        file_name = file.name.lower()
        allowed = [".docx", ".pdf", ".pptx", ".jpg", ".jpeg", ".png", ".webp"]
        ext = None
        for a in allowed:
            if file_name.endswith(a):
                ext = a
                break

        if not ext:
            return Response(
                error_response("Танҳо .docx, .pdf, .pptx, .jpg, .png файлҳо қабул мешаванд."),
                status=status.HTTP_400_BAD_REQUEST,
            )

        # File type муайян кунед
        if ext == ".docx":
            file_type = "docx"
        elif ext == ".pdf":
            file_type = "pdf"
        elif ext == ".pptx":
            file_type = "pptx"
        else:
            file_type = "image"

        # Job сохта мешавад
        from apps.videos.models import DocumentJob
        job = DocumentJob.objects.create(
            user=request.user,
            file=file,
            file_name=file.name,
            file_type=file_type,
            language=request.user.language,
        )

        # Threading тавассути худкор коркард
        import threading

        def run_pipeline():
            from apps.videos.tasks import process_document_pipeline
            process_document_pipeline(str(job.id))

        thread = threading.Thread(target=run_pipeline, daemon=True)
        thread.start()

        logger.info(f"Document job {job.id} started — type={file_type}, user={request.user.email}")

        return Response(
            success_response(
                "Файл қабул шуд. Коркард оғоз шуд.",
                {
                    "job_id": str(job.id),
                    "file_name": file.name,
                    "file_type": file_type,
                    "status": job.status,
                },
            ),
            status=status.HTTP_202_ACCEPTED,
        )




class DocumentJobDetailView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        tags=["Videos"],
    )
    def get(self, request, job_id):
        from apps.videos.models import DocumentJob
        try:
            job = DocumentJob.objects.get(id=job_id, user=request.user)
        except DocumentJob.DoesNotExist:
            return Response(
                error_response("Job пайдо нашуд."),
                status=status.HTTP_404_NOT_FOUND,
            )

        return Response(success_response("Job retrieved.", {
            "id": str(job.id),
            "file_name": job.file_name,
            "status": job.status,
            "language": job.language,
            "extracted_text_length": len(job.extracted_text),
            "ai_provider_used": job.ai_provider_used,
            "ai_result": job.ai_response,
            "error_message": job.error_message,
            "created_at": job.created_at,
            "completed_at": job.completed_at,
        }))


class DocumentJobStatusView(APIView):
    """Get document job status."""

    permission_classes = [IsAuthenticated]

    @extend_schema(
        responses={200: OpenApiResponse(description="Job status")},
        tags=["Videos"],
    )
    def get(self, request, job_id):
        from apps.videos.models import DocumentJob
        try:
            job = DocumentJob.objects.only(
                "id", "status", "error_message", "updated_at"
            ).get(id=job_id, user=request.user)
        except DocumentJob.DoesNotExist:
            return Response(
                error_response("Document job not found."),
                status=status.HTTP_404_NOT_FOUND,
            )

        return Response(
            success_response(
                "Status retrieved.",
                {
                    "id": str(job.id),
                    "status": job.status,
                    "error_message": job.error_message,
                    "updated_at": job.updated_at,
                },
            )
        )