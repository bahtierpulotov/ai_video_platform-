"""Core — Google OAuth Token Verification"""

import logging
from typing import Optional, Dict

logger = logging.getLogger(__name__)


def verify_google_token(token: str) -> Optional[Dict]:
    """
    Verify a Google ID token and return the decoded user info dict.
    Returns None if the token is invalid or verification fails.

    Uses Google's tokeninfo endpoint (no extra library required).
    For production, prefer google-auth library for local verification.
    """
    try:
        import httpx

        resp = httpx.get(
            "https://oauth2.googleapis.com/tokeninfo",
            params={"id_token": token},
            timeout=10,
        )

        if resp.status_code != 200:
            logger.warning(f"Google tokeninfo returned {resp.status_code}")
            return None

        payload = resp.json()

        # Validate required fields
        if "email" not in payload:
            logger.warning("Google token payload missing email field")
            return None

        if payload.get("email_verified") != "true":
            logger.warning(f"Google email not verified: {payload.get('email')}")
            return None

        return {
            "email": payload["email"],
            "given_name": payload.get("given_name", ""),
            "family_name": payload.get("family_name", ""),
            "picture": payload.get("picture", ""),
            "sub": payload.get("sub", ""),
        }

    except Exception as exc:
        logger.error(f"Google token verification error: {exc}")
        return None
