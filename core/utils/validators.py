"""
Core — URL and Platform Validators
Detects video platform from URL and validates it's supported.
"""

import re
from urllib.parse import urlparse
from typing import Optional


# Platform detection patterns
PLATFORM_PATTERNS = {
    "youtube": [
        r"(?:https?://)?(?:www\.)?youtube\.com/watch\?v=[\w-]+",
        r"(?:https?://)?(?:www\.)?youtube\.com/shorts/[\w-]+",
        r"(?:https?://)?youtu\.be/[\w-]+",
    ],
    "tiktok": [
        r"(?:https?://)?(?:www\.)?tiktok\.com/@[\w.]+/video/\d+",
        r"(?:https?://)?(?:vm|vt)\.tiktok\.com/[\w]+",
    ],
    "instagram": [
        r"(?:https?://)?(?:www\.)?instagram\.com/(?:p|reel|tv)/[\w-]+",
    ],
}


def detect_platform(url: str) -> str:
    """
    Detect which platform a URL belongs to.
    Returns the platform name or 'unknown'.
    """
    for platform, patterns in PLATFORM_PATTERNS.items():
        for pattern in patterns:
            if re.match(pattern, url, re.IGNORECASE):
                return platform
    return "unknown"


def validate_video_url(url: str) -> Optional[str]:
    """
    Validate and detect platform for a given URL.
    Returns platform name if valid, None if unsupported.
    """
    try:
        parsed = urlparse(url)
        if not parsed.scheme or not parsed.netloc:
            return None
    except Exception:
        return None

    platform = detect_platform(url)
    return platform if platform != "unknown" else None


def is_youtube_url(url: str) -> bool:
    return detect_platform(url) == "youtube"


def is_tiktok_url(url: str) -> bool:
    return detect_platform(url) == "tiktok"


def is_instagram_url(url: str) -> bool:
    return detect_platform(url) == "instagram"
