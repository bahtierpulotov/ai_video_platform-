import logging
import base64
from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated, IsAdminUser
from rest_framework.response import Response
from rest_framework.parsers import MultiPartParser, FormParser
from drf_spectacular.utils import extend_schema, OpenApiResponse
from drf_spectacular.utils import inline_serializer
from rest_framework import serializers

from django.conf import settings
from core.utils.responses import success_response, error_response

logger = logging.getLogger(__name__)


class AIProviderStatusView(APIView):
    permission_classes = [IsAuthenticated, IsAdminUser]

    @extend_schema(tags=["AI"])
    def get(self, request):
        providers = settings.AI_PROVIDERS
        result = {}
        for name, cfg in providers.items():
            result[name] = {
                "enabled": cfg.get("enabled", False),
                "model": cfg.get("model", ""),
                "has_api_key": bool(cfg.get("api_key")),
                "priority": cfg.get("priority", 99),
                "use_for_long_context": cfg.get("use_for_long_context", False),
            }
        return Response(success_response("AI provider status.", result))


class AIRouterTestView(APIView):
    permission_classes = [IsAuthenticated, IsAdminUser]

    @extend_schema(tags=["AI"])
    def post(self, request):
        transcript = request.data.get("transcript", "")
        language = request.data.get("language", "en")

        if not transcript:
            return Response(error_response("transcript field is required."), status=400)

        from apps.ai_engine.router import AIRouter
        router = AIRouter()
        result = router.analyze(
            transcript=transcript,
            language=language,
            video_title=request.data.get("video_title", ""),
            platform=request.data.get("platform", ""),
        )

        if result is None:
            return Response(error_response("All AI providers failed."), status=502)

        return Response(success_response("AI analysis complete.", result))


class OCRTestView(APIView):
    """
    Расмро PaddleOCR тавассути текст мегардонад, баъд AI таҳлил мекунад.
    Натиҷа DocumentJob-да сақланади → историяда кўринади.
    """
    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser]

    @extend_schema(
        tags=["AI"],
        summary="Расм → OCR → AI таҳлил",
        request=inline_serializer(
            name="OCRTestRequest",
            fields={
                "image": serializers.ImageField(help_text="Расм (jpg, png, webp)"),
                "language": serializers.CharField(default="en", required=False),
            },
        ),
        responses={
            200: OpenApiResponse(description="OCR + AI натиҷа"),
            400: OpenApiResponse(description="Расм нест"),
            503: OpenApiResponse(description="OCR насб нашудааст"),
        },
    )
    def post(self, request):
        from apps.ai_engine.ocr_service import OCRService
        from apps.ai_engine.router import AIRouter
        from apps.videos.models import DocumentJob

        if not OCRService.is_available():
            return Response(
                error_response("OCR насб нашудааст."),
                status=503,
            )

        image_file = request.FILES.get("image")
        if not image_file:
            return Response(error_response("image файл лозим аст."), status=400)

        language = request.data.get("language", "en")
        file_name = image_file.name

        # ── DocumentJob сохтем (расм сифатида) ───────────────────────
        job = DocumentJob.objects.create(
            user=request.user,
            file=image_file,
            file_name=file_name,
            file_type="image",
            language=language,
            status=DocumentJob.Status.PROCESSING,
        )

        # ── Base64 ────────────────────────────────────────────────────
        image_file.seek(0)
        image_bytes = image_file.read()
        image_b64 = base64.b64encode(image_bytes).decode("utf-8")

        # ── OCR ───────────────────────────────────────────────────────
        logger.info(f"[OCRTest] user={request.user.email}, файл={file_name}, job={job.id}")
        ocr_text = OCRService.extract_text_from_base64(image_b64, file_name)

        if not ocr_text:
            job.mark_failed("OCR матн ёфт накард.")
            return Response(
                success_response(
                    "OCR матн ёфт накард.",
                    {
                        "ocr_text": "",
                        "ocr_found": False,
                        "ai_analysis": None,
                        "file_name": file_name,
                        "job_id": str(job.id),
                    },
                )
            )

        job.extracted_text = ocr_text
        job.status = DocumentJob.Status.ANALYZING
        job.save(update_fields=["extracted_text", "status"])

        # ── AI ────────────────────────────────────────────────────────
        router = AIRouter()
        ai_result = router.analyze_document(
            text=f"IMAGE:{image_b64}",
            language=language,
            file_name=file_name,
        )

        if ai_result:
            job.mark_completed(
                ai_response=ai_result["response"],
                provider=ai_result["provider"],
                model=ai_result["model"],
            )
        else:
            job.mark_failed("AI таҳлил нашуд.")

        return Response(
            success_response(
                "OCR + AI таҳлил муваффақ шуд.",
                {
                    "ocr_text": ocr_text,
                    "ocr_found": True,
                    "ocr_char_count": len(ocr_text),
                    "file_name": file_name,
                    "language": language,
                    "job_id": str(job.id),
                    "ai_analysis": ai_result,
                },
            )
        )