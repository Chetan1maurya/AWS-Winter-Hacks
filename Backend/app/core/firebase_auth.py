import json
from pathlib import Path
from typing import Any, Optional

import firebase_admin
from firebase_admin import auth as firebase_auth
from firebase_admin import credentials

from app.core.auth import AuthenticatedUser
from app.core.config import Settings
from app.core.exceptions import AuthenticationError
from app.core.logging import get_logger

logger = get_logger(__name__)

_firebase_app: Optional[firebase_admin.App] = None


def _get_or_init_firebase_app(settings: Settings) -> firebase_admin.App:
    """Lazily initialize the Firebase Admin SDK app from environment configuration."""
    global _firebase_app
    if _firebase_app is not None:
        return _firebase_app

    try:
        _firebase_app = firebase_admin.get_app()
        return _firebase_app
    except ValueError:
        pass

    cred = None
    if settings.firebase_service_account_json.strip():
        try:
            service_account_info = json.loads(settings.firebase_service_account_json)
            cred = credentials.Certificate(service_account_info)
        except Exception as exc:
            logger.error("Invalid FIREBASE_SERVICE_ACCOUNT_JSON configuration")
            raise AuthenticationError("Firebase authentication is misconfigured.") from exc
    elif settings.firebase_credentials_path.strip():
        cred_path = Path(settings.firebase_credentials_path.strip())
        if not cred_path.exists():
            logger.error("FIREBASE_CREDENTIALS_PATH file not found")
            raise AuthenticationError("Firebase credentials file was not found.")
        cred = credentials.Certificate(str(cred_path))

    options: dict[str, Any] = {}
    if settings.firebase_project_id.strip():
        options["projectId"] = settings.firebase_project_id.strip()

    if cred is not None:
        _firebase_app = firebase_admin.initialize_app(cred, options=options or None)
    elif options:
        _firebase_app = firebase_admin.initialize_app(options=options)
    else:
        _firebase_app = firebase_admin.initialize_app()

    return _firebase_app


def verify_firebase_id_token(
    id_token: str,
    settings: Settings,
    *,
    verify_fn: Optional[Any] = None,
) -> AuthenticatedUser:
    """
    Verify a Firebase ID token and enforce Google Sign-In (`google.com`) only.
    """
    if not id_token or not id_token.strip():
        raise AuthenticationError("Missing Firebase ID token.")

    try:
        if verify_fn is None:
            app = _get_or_init_firebase_app(settings)
            decoded: dict[str, Any] = firebase_auth.verify_id_token(
                id_token,
                app=app,
                check_revoked=False,
            )
        else:
            decoded = verify_fn(id_token)
    except AuthenticationError:
        raise
    except firebase_auth.ExpiredIdTokenError as exc:
        raise AuthenticationError("Your session has expired. Please sign in with Google again.") from exc
    except firebase_auth.RevokedIdTokenError as exc:
        raise AuthenticationError("Your session has been revoked. Please sign in again.") from exc
    except firebase_auth.InvalidIdTokenError as exc:
        raise AuthenticationError("Invalid Firebase authentication token.") from exc
    except Exception as exc:
        logger.warning(
            "Firebase token verification failed",
            extra={"error_type": type(exc).__name__, "error": str(exc)},
        )
        raise AuthenticationError(
            f"Unable to verify Firebase authentication token ({type(exc).__name__})."
        ) from exc

    uid = decoded.get("uid") or decoded.get("sub")
    if not isinstance(uid, str) or not uid.strip():
        raise AuthenticationError("Firebase token is missing user identifier.")

    sign_in_provider = (decoded.get("firebase") or {}).get("sign_in_provider")
    if sign_in_provider != "google.com":
        raise AuthenticationError("Only Google Sign-In is permitted for Andaaz Se.")

    return AuthenticatedUser(
        user_id=uid.strip(),
        email=decoded.get("email"),
        name=decoded.get("name"),
        picture=decoded.get("picture"),
        provider="google.com",
        claims=decoded,
    )
