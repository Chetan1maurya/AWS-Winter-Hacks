import base64
import hashlib
import hmac
import json
import time
from dataclasses import dataclass
from typing import Any, Optional

from app.core.exceptions import AuthenticationError


@dataclass(frozen=True)
class AuthenticatedUser:
    """Verified user identity extracted from a signed JWT."""

    user_id: str
    claims: dict[str, Any]


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(segment: str) -> bytes:
    padding = "=" * (-len(segment) % 4)
    try:
        return base64.urlsafe_b64decode(segment + padding)
    except Exception as exc:
        raise AuthenticationError("Malformed authentication token encoding.") from exc


def create_access_token(
    user_id: str,
    secret: str,
    *,
    expires_in_seconds: int = 3600,
    issuer: str = "andaaz-se",
    extra_claims: Optional[dict[str, Any]] = None,
) -> str:
    """Create a signed HS256 JWT access token."""
    if not secret:
        raise ValueError("JWT secret must not be empty.")
    if not user_id or not user_id.strip():
        raise ValueError("user_id must not be empty.")

    now = int(time.time())
    header = {"alg": "HS256", "typ": "JWT"}
    payload: dict[str, Any] = {
        "sub": user_id.strip(),
        "iss": issuer,
        "iat": now,
        "exp": now + expires_in_seconds,
    }
    if extra_claims:
        payload.update(extra_claims)

    header_b64 = _b64url_encode(json.dumps(header, separators=(",", ":")).encode("utf-8"))
    payload_b64 = _b64url_encode(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
    signing_input = f"{header_b64}.{payload_b64}".encode("ascii")
    signature = hmac.new(secret.encode("utf-8"), signing_input, hashlib.sha256).digest()
    return f"{header_b64}.{payload_b64}.{_b64url_encode(signature)}"


def verify_access_token(
    token: str,
    secret: str,
    *,
    expected_issuer: Optional[str] = None,
) -> AuthenticatedUser:
    """Verify an HS256 JWT signature, expiry, issuer, and subject claim."""
    if not secret:
        raise AuthenticationError("Server authentication secret is not configured.")

    parts = token.split(".")
    if len(parts) != 3:
        raise AuthenticationError("Invalid authentication token format.")

    header_b64, payload_b64, signature_b64 = parts

    try:
        header = json.loads(_b64url_decode(header_b64))
        payload = json.loads(_b64url_decode(payload_b64))
    except AuthenticationError:
        raise
    except Exception as exc:
        raise AuthenticationError("Invalid authentication token payload.") from exc

    if not isinstance(header, dict) or header.get("alg") != "HS256":
        raise AuthenticationError("Unsupported authentication token algorithm.")

    signing_input = f"{header_b64}.{payload_b64}".encode("ascii")
    expected_sig = hmac.new(secret.encode("utf-8"), signing_input, hashlib.sha256).digest()
    actual_sig = _b64url_decode(signature_b64)

    if not hmac.compare_digest(expected_sig, actual_sig):
        raise AuthenticationError("Invalid authentication token signature.")

    if not isinstance(payload, dict):
        raise AuthenticationError("Invalid authentication token claims.")

    exp = payload.get("exp")
    if not isinstance(exp, (int, float)) or exp <= time.time():
        raise AuthenticationError("Authentication token has expired.")

    if expected_issuer and payload.get("iss") != expected_issuer:
        raise AuthenticationError("Invalid authentication token issuer.")

    subject = payload.get("sub")
    if not isinstance(subject, str) or not subject.strip():
        raise AuthenticationError("Authentication token is missing subject.")

    return AuthenticatedUser(user_id=subject.strip(), claims=payload)
