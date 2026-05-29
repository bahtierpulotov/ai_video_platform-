"""
AI Engine — Base Provider
Abstract interface that all AI providers must implement.
"""

import logging
from abc import ABC, abstractmethod
from typing import Optional

logger = logging.getLogger(__name__)


class BaseAIProvider(ABC):
    """
    Abstract base class for all AI providers.
    Each provider must implement `analyze()`.
    """

    name: str = "base"
    model: str = ""

    def __init__(self, api_key: str, model: str, max_tokens: int = 4096):
        self.api_key = api_key
        self.model = model
        self.max_tokens = max_tokens

    @abstractmethod
    def analyze(self, prompt: str) -> Optional[str]:
        """
        Send prompt to the AI model and return the raw text response.
        Returns None if the call fails.
        """
        pass

    def is_available(self) -> bool:
        """Returns True if the provider has a valid API key configured."""
        return bool(self.api_key)

    def _build_system_prompt(self, language: str) -> str:
        """Build a system prompt instructing the AI to respond in the user's language."""
        from django.conf import settings

        language_name = settings.SUPPORTED_LANGUAGES.get(language, "English")
        return (
            f"You are an expert video content analyst. "
            f"You MUST respond ONLY in {language_name}. "
            f"Your analysis must be thorough, clear, and well-structured. "
            f"Always return valid JSON matching the requested schema."
        )

    def _build_analysis_prompt(
        self,
        transcript: str,
        language: str,
        video_title: str = "",
        platform: str = "",
    ) -> str:
        """
        Build the full analysis prompt containing the transcript.
        The AI is asked to return structured JSON.
        """
        from django.conf import settings

        language_name = settings.SUPPORTED_LANGUAGES.get(language, "English")
        title_line = f"Video Title: {video_title}\n" if video_title else ""
        platform_line = f"Platform: {platform}\n" if platform else ""

        return f"""
{title_line}{platform_line}
Transcript:
\"\"\"
{transcript}
\"\"\"

Analyze the above video transcript and return a JSON object with this exact structure:
{{
  "main_topic": "A concise one-sentence description of the video's main topic",
  "full_explanation": "A comprehensive paragraph explaining everything discussed in the video",
  "key_points": [
    "Key point 1",
    "Key point 2",
    "Key point 3"
  ],
  "simple_breakdown": "A simple, easy-to-understand summary for a general audience",
  "sentiment": "positive | neutral | negative",
  "content_type": "educational | entertainment | news | tutorial | review | other",
  "estimated_duration_category": "short (< 3 min) | medium (3-15 min) | long (> 15 min)"
}}

CRITICAL RULES:
- Respond ONLY in {language_name}
- Return ONLY valid JSON — no markdown, no extra text
- All string values must be in {language_name}
- key_points must be a list of at least 3 items
""".strip()
