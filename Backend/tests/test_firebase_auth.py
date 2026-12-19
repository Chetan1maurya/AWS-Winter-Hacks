import pytest
from firebase_admin import auth as firebase_auth

from app.core.exceptions import AuthenticationError
from app.core.firebase_auth import verify_firebase_id_token
from tests.conftest import auth_headers_for


def test_verify_firebase_google_token_success(test_settings):
    def fake_verify(token: str):
        assert token == "valid-google-id-token"
        return {
            "uid": "firebase-uid-123",
            "email": "nani@example.com",
            "name": "Harpreet Kaur",
            "picture": "https://lh3.googleusercontent.com/avatar.png",
            "firebase": {"sign_in_provider": "google.com"},
        }

    user = verify_firebase_id_token(
        "valid-google-id-token",
        test_settings,
        verify_fn=fake_verify,
    )
    assert user.user_id == "firebase-uid-123"
    assert user.email == "nani@example.com"
    assert user.name == "Harpreet Kaur"
    assert user.provider == "google.com"


def test_verify_firebase_rejects_non_google_provider(test_settings):
    def fake_verify(_token: str):
        return {
            "uid": "firebase-uid-999",
            "email": "user@example.com",
            "firebase": {"sign_in_provider": "password"},
        }

    with pytest.raises(AuthenticationError, match="Google Sign-In"):
        verify_firebase_id_token("email-pass-token", test_settings, verify_fn=fake_verify)


def test_verify_firebase_rejects_expired_and_invalid_tokens(test_settings):
    def raise_expired(_token: str):
        raise firebase_auth.ExpiredIdTokenError("expired", None)

    with pytest.raises(AuthenticationError, match="expired"):
        verify_firebase_id_token("expired-token", test_settings, verify_fn=raise_expired)

    def raise_invalid(_token: str):
        raise firebase_auth.InvalidIdTokenError("invalid")

    with pytest.raises(AuthenticationError, match="Invalid"):
        verify_firebase_id_token("bad-token", test_settings, verify_fn=raise_invalid)


def test_auth_me_endpoint_requires_auth_and_returns_profile(client):
    unauth = client.get("/api/auth/me")
    assert unauth.status_code == 401

    headers = auth_headers_for("google-user-42")
    me = client.get("/api/auth/me", headers=headers)
    assert me.status_code == 200
    body = me.json()
    assert body["user_id"] == "google-user-42"
