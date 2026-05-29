"""
AI Engine — Provider Implementations
OpenAI, Google Gemini, Anthropic Claude, DeepSeek, Groq.
"""

import logging
from typing import Optional
from apps.ai_engine.base import BaseAIProvider

logger = logging.getLogger(__name__)


# ─────────────────────────────────────────────
# OPENAI GPT
# ─────────────────────────────────────────────
class OpenAIProvider(BaseAIProvider):
    name = "openai"

    def analyze(self, prompt: str, system_prompt: str = "") -> Optional[str]:
        try:
            from openai import OpenAI

            client = OpenAI(api_key=self.api_key)
            messages = []
            if system_prompt:
                messages.append({"role": "system", "content": system_prompt})
            messages.append({"role": "user", "content": prompt})

            response = client.chat.completions.create(
                model=self.model,
                messages=messages,
                max_tokens=self.max_tokens,
                temperature=0.3,
                response_format={"type": "json_object"},
            )
            return response.choices[0].message.content

        except Exception as exc:
            logger.warning(f"[OpenAI] Request failed: {exc}")
            return None


# ─────────────────────────────────────────────
# GOOGLE GEMINI (yangi google.genai)
# ─────────────────────────────────────────────
class GeminiProvider(BaseAIProvider):
    name = "gemini"

    def analyze(self, prompt: str, system_prompt: str = "") -> Optional[str]:
        try:
            from google import genai
            from google.genai import types

            client = genai.Client(api_key=self.api_key)

            response = client.models.generate_content(
                model=self.model,
                contents=prompt,
                config=types.GenerateContentConfig(
                    system_instruction=system_prompt or None,
                    max_output_tokens=self.max_tokens,
                    temperature=0.3,
                    response_mime_type="application/json",
                ),
            )
            return response.text

        except Exception as exc:
            logger.warning(f"[Gemini] Request failed: {exc}")
            return None


# ─────────────────────────────────────────────
# ANTHROPIC CLAUDE
# ─────────────────────────────────────────────
class ClaudeProvider(BaseAIProvider):
    name = "claude"

    def analyze(self, prompt: str, system_prompt: str = "") -> Optional[str]:
        try:
            import anthropic

            client = anthropic.Anthropic(api_key=self.api_key)
            kwargs = {
                "model": self.model,
                "max_tokens": self.max_tokens,
                "messages": [{"role": "user", "content": prompt}],
            }
            if system_prompt:
                kwargs["system"] = system_prompt

            response = client.messages.create(**kwargs)
            return response.content[0].text

        except Exception as exc:
            logger.warning(f"[Claude] Request failed: {exc}")
            return None


# ─────────────────────────────────────────────
# DEEPSEEK
# ─────────────────────────────────────────────
class DeepSeekProvider(BaseAIProvider):
    name = "deepseek"
    BASE_URL = "https://api.deepseek.com/v1"

    def analyze(self, prompt: str, system_prompt: str = "") -> Optional[str]:
        try:
            from openai import OpenAI

            client = OpenAI(api_key=self.api_key, base_url=self.BASE_URL)
            messages = []
            if system_prompt:
                messages.append({"role": "system", "content": system_prompt})
            messages.append({"role": "user", "content": prompt})

            response = client.chat.completions.create(
                model=self.model,
                messages=messages,
                max_tokens=self.max_tokens,
                temperature=0.3,
            )
            return response.choices[0].message.content

        except Exception as exc:
            logger.warning(f"[DeepSeek] Request failed: {exc}")
            return None


# ─────────────────────────────────────────────
# GROQ
# ─────────────────────────────────────────────
class GroqProvider(BaseAIProvider):
    name = "groq"

    def analyze(self, prompt: str, system_prompt: str = "") -> Optional[str]:
        try:
            from groq import Groq

            client = Groq(api_key=self.api_key)
            messages = []
            if system_prompt:
                messages.append({"role": "system", "content": system_prompt})
            messages.append({"role": "user", "content": prompt})

            response = client.chat.completions.create(
                model=self.model,
                messages=messages,
                max_tokens=self.max_tokens,
                temperature=0.3,
                response_format={"type": "json_object"},
            )
            return response.choices[0].message.content

        except Exception as exc:
            logger.warning(f"[Groq] Request failed: {exc}")
            return None