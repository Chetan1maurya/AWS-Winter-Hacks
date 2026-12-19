from dataclasses import dataclass
from typing import Any, Optional


@dataclass(frozen=True)
class AuthenticatedUser:
    """Verified user identity extracted from a Firebase ID token."""

    user_id: str
    claims: dict[str, Any]
    email: Optional[str] = None
    name: Optional[str] = None
    picture: Optional[str] = None
    provider: str = "google.com"
