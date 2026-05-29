"""
AI Engine — Router
Видео, ҳуҷҷат ва расмро ба AI мефиристад.

Расм: PaddleOCR → текст → AI  (Vision API истифода намешавад)
"""

import json
import logging
from typing import Optional, Dict, Any
from django.conf import settings

logger = logging.getLogger(__name__)


# ─────────────────────────────────────────────
# PROMPT BUILDERS
# ─────────────────────────────────────────────

def _build_system_prompt(language: str) -> str:
    language_name = settings.SUPPORTED_LANGUAGES.get(language, "English")
    return (
        f"You are an expert content analyst. "
        f"You MUST respond ONLY in {language_name}. "
        f"Always return valid JSON matching the requested schema."
    )


def _build_analysis_prompt(transcript, language, video_title="", platform=""):
    language_name = settings.SUPPORTED_LANGUAGES.get(language, "English")
    title_line = f"Video Title: {video_title}\n" if video_title else ""
    return f"""
{title_line}
Transcript:
\"\"\"{transcript}\"\"\"

Return this JSON:
{{
  "main_topic": "one sentence topic",
  "full_explanation": "full paragraph explanation",
  "key_points": ["point 1", "point 2", "point 3"],
  "simple_breakdown": "simple summary",
  "sentiment": "positive | neutral | negative",
  "content_type": "educational | entertainment | news | tutorial | review | other",
  "estimated_duration_category": "short | medium | long"
}}

CRITICAL: Respond ONLY in {language_name}. Return ONLY valid JSON.
""".strip()


def _build_document_prompt(text: str, language: str, file_name: str = "") -> str:
    language_name = settings.SUPPORTED_LANGUAGES.get(language, "English")
    name_line = f"Document: {file_name}\n" if file_name else ""
    return f"""
{name_line}
Content:
\"\"\"{text}\"\"\"

Analyze this document and return JSON:
{{
  "main_topic": "main topic of the document",
  "full_explanation": "comprehensive explanation",
  "key_points": ["point 1", "point 2", "point 3"],
  "simple_breakdown": "simple summary",
  "sentiment": "positive | neutral | negative",
  "content_type": "report | article | letter | contract | educational | other",
  "estimated_length": "short | medium | long"
}}

CRITICAL: Respond ONLY in {language_name}. Return ONLY valid JSON.
""".strip()


def _build_image_ocr_prompt(ocr_text: str, language: str, file_name: str = "") -> str:
    """
    Расм OCR тавассути матн шуд — ҳамон матнро ба AI медиҳем.
    """
    language_name = settings.SUPPORTED_LANGUAGES.get(language, "English")
    name_line = f"Image File: {file_name}\n" if file_name else ""
    return f"""
{name_line}
The following text was extracted from an image using OCR:
\"\"\"{ocr_text}\"\"\"

Analyze this extracted text and return JSON:
{{
  "main_topic": "main topic found in the image text",
  "full_explanation": "comprehensive explanation of what the image contains",
  "key_points": ["point 1", "point 2", "point 3"],
  "simple_breakdown": "simple summary of the image content",
  "sentiment": "positive | neutral | negative",
  "content_type": "photo | diagram | chart | screenshot | document | text | other",
  "estimated_length": "simple | medium | complex"
}}

CRITICAL: Respond ONLY in {language_name}. Return ONLY valid JSON.
""".strip()


# ─────────────────────────────────────────────
# AI ROUTER
# ─────────────────────────────────────────────

class AIRouter:

    def __init__(self):
        self.providers = self._build_provider_chain()

    def _build_provider_chain(self):
        from apps.ai_engine.providers import (
            OpenAIProvider, GeminiProvider, ClaudeProvider,
            DeepSeekProvider, GroqProvider,
        )
        PROVIDER_CLASSES = {
            "openai": OpenAIProvider,
            "gemini": GeminiProvider,
            "claude": ClaudeProvider,
            "deepseek": DeepSeekProvider,
            "groq": GroqProvider,
        }
        providers = []
        config = settings.AI_PROVIDERS
        for name, cls in PROVIDER_CLASSES.items():
            cfg = config.get(name, {})
            if not cfg.get("enabled", False):
                continue
            api_key = cfg.get("api_key", "")
            if not api_key:
                logger.debug(f"[Router] Skipping {name} — no API key configured")
                continue
            instance = cls(
                api_key=api_key,
                model=cfg["model"],
                max_tokens=cfg.get("max_tokens", 4096),
            )
            providers.append((cfg.get("priority", 99), name, instance))
        providers.sort(key=lambda x: x[0])
        logger.info(f"[Router] Provider chain: {[p[1] for p in providers]}")
        return providers

    # ── Видео транскрипт ──────────────────────────────────────────────
    def analyze(self, transcript, language, video_title="", platform=""):
        """Видео транскриптро таҳлил мекунад."""
        if not self.providers:
            logger.error("[Router] No AI providers configured.")
            return None

        system_prompt = _build_system_prompt(language)
        user_prompt = _build_analysis_prompt(transcript, language, video_title, platform)
        return self._run_providers(system_prompt, user_prompt)

    # ── Ҳуҷҷат / Расм ────────────────────────────────────────────────
    def analyze_document(self, text: str, language: str, file_name: str = "") -> Optional[Dict[str, Any]]:
        """
        Ҳуҷҷат ё расмро таҳлил мекунад.

        Агар text "IMAGE:<base64>" бошад:
            1. PaddleOCR расмро ба матн мегардонад
            2. Ҳамон матнро ба AI мефиристад  ← Vision API нест!
        """
        if not self.providers:
            return None

        # ── Расм аст ──────────────────────────────────
        if text.startswith("IMAGE:"):
            image_b64 = text[6:]
            return self._analyze_image_via_ocr(image_b64, language, file_name)

        # ── Ҳуҷҷати матнӣ аст ─────────────────────────
        system_prompt = _build_system_prompt(language)
        user_prompt = _build_document_prompt(text, language, file_name)
        return self._run_providers(system_prompt, user_prompt)

    # ── OCR → AI ─────────────────────────────────────────────────────
    def _analyze_image_via_ocr(
        self, image_b64: str, language: str, file_name: str = ""
    ) -> Optional[Dict[str, Any]]:
        """
        PaddleOCR тавассути расмро ба матн мегардонад,
        баъд матнро ба AI мефиристад.

        Vision API ИСТИФОДА НАМЕШАВАД.
        """
        from apps.ai_engine.ocr_service import OCRService

        # 1. OCR
        logger.info(f"[Router] Расм → PaddleOCR: {file_name or 'unnamed'}")
        ocr_text = OCRService.extract_text_from_base64(image_b64, file_name)

        if not ocr_text:
            logger.warning(
                "[Router] PaddleOCR матн ёфт накард — расм шояд матн надорад ё хонда нашуд."
            )
            return {
                "response": {
                    "main_topic": "Image with no readable text",
                    "full_explanation": (
                        "The image was processed with PaddleOCR but no text could be extracted. "
                        "The image may contain only visual elements without text content."
                    ),
                    "key_points": [
                        "No text found in image",
                        "Image processed via OCR (PaddleOCR)",
                        "Consider uploading an image with visible text",
                    ],
                    "simple_breakdown": "No readable text was detected in this image.",
                    "sentiment": "neutral",
                    "content_type": "photo",
                    "estimated_length": "simple",
                    "ocr_text": "",
                    "ocr_used": True,
                },
                "provider": "paddleocr",
                "model": "PaddleOCR (offline)",
                "ocr_used": True,
            }

        logger.info(f"[Router] OCR натиҷа: {len(ocr_text)} ҳарф → AI-га фиристода мешавад")

        # 2. OCR матнро ба AI фиристем
        system_prompt = _build_system_prompt(language)
        user_prompt = _build_image_ocr_prompt(ocr_text, language, file_name)

        result = self._run_providers(system_prompt, user_prompt)

        if result:
            # OCR матнро натиҷага илова мекунем
            result["response"]["ocr_text"] = ocr_text
            result["response"]["ocr_used"] = True
            result["ocr_used"] = True
            result["ocr_text"] = ocr_text

        return result

    # ── Умумии провайдерҳо ───────────────────────────────────────────
    def _run_providers(
        self, system_prompt: str, user_prompt: str
    ) -> Optional[Dict[str, Any]]:
        """Провайдерҳоро навбатӣ санҷида натиҷа мебарорад."""
        for priority, provider_name, provider in self.providers:
            logger.info(f"[Router] Trying provider: {provider_name} ({provider.model})")
            try:
                raw = provider.analyze(prompt=user_prompt, system_prompt=system_prompt)
            except Exception as exc:
                logger.warning(f"[Router] {provider_name} exception: {exc}")
                raw = None

            if raw is None:
                logger.warning(f"[Router] {provider_name} returned None — next provider")
                continue

            parsed = self._parse_response(raw, provider_name)
            if parsed is None:
                logger.warning(f"[Router] {provider_name} bad JSON — next provider")
                continue

            logger.info(f"[Router] SUCCESS — provider={provider_name}, model={provider.model}")
            return {
                "response": parsed,
                "provider": provider_name,
                "model": provider.model,
            }

        logger.error("[Router] All AI providers exhausted.")
        return None

    # ── JSON парсер ───────────────────────────────────────────────────
    def _parse_response(self, raw, provider_name):
        if not raw:
            return None
        cleaned = raw.strip()
        if cleaned.startswith("```"):
            lines = cleaned.split("\n")
            cleaned = "\n".join(lines[1:-1]) if len(lines) > 2 else cleaned
        try:
            parsed = json.loads(cleaned)
        except json.JSONDecodeError as exc:
            logger.warning(f"[Router] JSON parse error from {provider_name}: {exc}")
            return None
        required_keys = {"main_topic", "full_explanation", "key_points", "simple_breakdown"}
        missing = required_keys - set(parsed.keys())
        for key in missing:
            parsed[key] = [] if key == "key_points" else ""
        return parsed