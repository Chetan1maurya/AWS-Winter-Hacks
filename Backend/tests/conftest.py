import base64
import io
import sys
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from firebase_admin import auth as firebase_auth

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.api.dependencies import (  # noqa: E402
    get_recipe_repository,
    get_review_repository,
    get_storage_service,
    get_video_processing_service,
)
from app.core import firebase_auth as fb_auth_module  # noqa: E402
from app.core.config import Settings, get_settings  # noqa: E402
from app.main import create_app  # noqa: E402
from app.repositories.local import LocalRecipeRepository, LocalReviewRepository  # noqa: E402
from app.services.storage import StorageService  # noqa: E402

VALID_MP4_HEADER = b"\x00\x00\x00\x20ftypisom\x00\x00\x02\x00isomiso2"
VALID_MOV_HEADER = b"\x00\x00\x00\x14ftypqt  \x00\x00\x00\x00qt  "
VALID_MP3_HEADER = b"ID3\x04\x00\x00\x00\x00\x00\x00"
VALID_WAV_HEADER = b"RIFF$\x00\x00\x00WAVEfmt "


def b64(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii")


class FakeS3Client:
    """In-memory mock of boto3 S3 client for deterministic presigned URL and object checks."""

    def __init__(
        self,
        should_fail: bool = False,
        stored_bytes: bytes = VALID_MP4_HEADER,
        stored_size: int = 4096,
    ) -> None:
        self.should_fail = should_fail
        self.stored_bytes = stored_bytes
        self.stored_size = stored_size
        self.calls: list[dict[str, Any]] = []

    def generate_presigned_url(
        self,
        ClientMethod: str,
        Params: dict[str, Any],
        ExpiresIn: int,
    ) -> str:
        if self.should_fail:
            from botocore.exceptions import ClientError

            raise ClientError(
                {"Error": {"Code": "InternalError", "Message": "Simulated S3 failure"}},
                ClientMethod,
            )
        self.calls.append({"method": ClientMethod, "params": Params, "expires": ExpiresIn})
        key = Params["Key"]
        if ClientMethod == "upload_part":
            part = Params["PartNumber"]
            return f"https://s3.mock.local/{key}?partNumber={part}&X-Amz-Signature=mock"
        return f"https://s3.mock.local/{key}?X-Amz-Signature=mock"

    def create_multipart_upload(
        self,
        Bucket: str,
        Key: str,
        ContentType: str,
    ) -> dict[str, str]:
        if self.should_fail:
            from botocore.exceptions import ClientError

            raise ClientError(
                {"Error": {"Code": "InternalError", "Message": "Simulated S3 failure"}},
                "CreateMultipartUpload",
            )
        return {"UploadId": "mock-upload-id-123"}

    def head_object(self, Bucket: str, Key: str) -> dict[str, Any]:
        if self.should_fail:
            from botocore.exceptions import ClientError

            raise ClientError(
                {"Error": {"Code": "NoSuchKey", "Message": "Not found"}},
                "HeadObject",
            )
        return {"ContentLength": self.stored_size}

    def get_object(self, Bucket: str, Key: str, Range: str = "") -> dict[str, Any]:
        if self.should_fail:
            from botocore.exceptions import ClientError

            raise ClientError(
                {"Error": {"Code": "NoSuchKey", "Message": "Not found"}},
                "GetObject",
            )
        return {"Body": io.BytesIO(self.stored_bytes)}

    def delete_object(self, Bucket: str, Key: str) -> dict[str, Any]:
        if self.should_fail:
            from botocore.exceptions import ClientError

            raise ClientError(
                {"Error": {"Code": "InternalError", "Message": "Simulated S3 delete failure"}},
                "DeleteObject",
            )
        self.calls.append({"method": "delete_object", "params": {"Bucket": Bucket, "Key": Key}})
        return {}


@pytest.fixture()
def test_settings(tmp_path: Path) -> Settings:
    return Settings(
        _env_file=None,
        app_env="test",
        firebase_project_id="andaaz-se-test",
        repository_backend="local",
        local_storage_path=str(tmp_path / "recipes.json"),
        local_reviews_storage_path=str(tmp_path / "reviews.json"),
        s3_bucket_name="andaaz-se-test-bucket",
        multipart_threshold_bytes=10 * 1024 * 1024,  # 10 MB for fast tests
        multipart_part_size_bytes=5 * 1024 * 1024,  # 5 MB parts
        max_upload_size_mb=50,  # 50 MB max in test
    )


@pytest.fixture()
def repo(test_settings: Settings) -> LocalRecipeRepository:
    return LocalRecipeRepository(storage_path=test_settings.local_storage_path)


@pytest.fixture()
def review_repo(test_settings: Settings) -> LocalReviewRepository:
    return LocalReviewRepository(storage_path=test_settings.local_reviews_storage_path)


@pytest.fixture()
def fake_s3() -> FakeS3Client:
    return FakeS3Client()


def auth_headers_for(user_id: str) -> dict[str, str]:
    return {"Authorization": f"Bearer firebase-test-token:{user_id}"}


@pytest.fixture()
def auth_headers() -> dict[str, str]:
    return auth_headers_for("fam-1")


@pytest.fixture()
def client(
    monkeypatch,
    test_settings: Settings,
    repo: LocalRecipeRepository,
    review_repo: LocalReviewRepository,
    fake_s3: FakeS3Client,
) -> TestClient:
    def _fake_verify_id_token(id_token: str, app=None, check_revoked: bool = False):
        if id_token == "expired-token":
            raise firebase_auth.ExpiredIdTokenError("Token expired", None)
        if id_token.startswith("firebase-test-token:"):
            uid = id_token.split(":", 1)[1]
            return {
                "uid": uid,
                "email": f"{uid}@example.com",
                "name": uid,
                "firebase": {"sign_in_provider": "google.com"},
            }
        raise firebase_auth.InvalidIdTokenError("Invalid token")

    monkeypatch.setattr(fb_auth_module, "_get_or_init_firebase_app", lambda _s: object())
    monkeypatch.setattr(firebase_auth, "verify_id_token", _fake_verify_id_token)

    app = create_app()
    app.dependency_overrides[get_settings] = lambda: test_settings
    app.dependency_overrides[get_recipe_repository] = lambda: repo
    app.dependency_overrides[get_review_repository] = lambda: review_repo
    app.dependency_overrides[get_storage_service] = lambda: StorageService(
        settings=test_settings,
        s3_client=fake_s3,
    )

    class _NoOpVideoProcessor:
        def process_recipe(self, _recipe_id):
            return None

    app.dependency_overrides[get_video_processing_service] = lambda: _NoOpVideoProcessor()
    with TestClient(app) as test_client:
        yield test_client
