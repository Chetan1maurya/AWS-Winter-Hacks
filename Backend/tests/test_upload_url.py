from uuid import UUID

from app.api.dependencies import get_storage_service
from app.services.storage import StorageService
from tests.conftest import (
    FakeS3Client,
    VALID_MOV_HEADER,
    VALID_MP3_HEADER,
    VALID_MP4_HEADER,
    VALID_WAV_HEADER,
    b64,
)


def test_presigned_single_upload_url_success(client, auth_headers):
    response = client.post(
        "/api/recipes/upload-url",
        headers=auth_headers,
        json={
            "file_name": "dal_makhani.mp4",
            "content_type": "video/mp4",
            "file_size": 4 * 1024 * 1024,
            "file_header_base64": b64(VALID_MP4_HEADER),
        },
    )
    assert response.status_code == 200
    body = response.json()
    UUID(body["recipe_id"])
    assert body["upload_mode"] == "single"
    assert body["video_s3_key"].startswith("recordings/fam-1/")
    assert body["video_s3_key"].endswith("/dal_makhani.mp4")
    assert "https://s3.mock.local/" in body["upload_url"]
    assert body["part_urls"] == []


def test_presigned_multipart_upload_for_large_file(client, auth_headers):
    response = client.post(
        "/api/recipes/upload-url",
        headers=auth_headers,
        json={
            "file_name": "wedding_biryani.mov",
            "content_type": "video/quicktime",
            "file_size": 12 * 1024 * 1024,
            "file_header_base64": b64(VALID_MOV_HEADER),
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["upload_mode"] == "multipart"
    assert body["upload_id"] == "mock-upload-id-123"
    assert len(body["part_urls"]) == 3
    assert body["part_urls"][0]["part_number"] == 1


def test_accepts_valid_mp3_and_wav_headers(client, auth_headers):
    mp3_res = client.post(
        "/api/recipes/upload-url",
        headers=auth_headers,
        json={
            "file_name": "voice_note.mp3",
            "content_type": "audio/mpeg",
            "file_size": 2048,
            "file_header_base64": b64(VALID_MP3_HEADER),
        },
    )
    assert mp3_res.status_code == 200

    wav_res = client.post(
        "/api/recipes/upload-url",
        headers=auth_headers,
        json={
            "file_name": "kitchen_audio.wav",
            "content_type": "audio/wav",
            "file_size": 4096,
            "file_header_base64": b64(VALID_WAV_HEADER),
        },
    )
    assert wav_res.status_code == 200


def test_rejects_zero_and_negative_file_sizes(client, auth_headers):
    for bad_size in (0, -1024):
        res = client.post(
            "/api/recipes/upload-url",
            headers=auth_headers,
            json={
                "file_name": "dal.mp4",
                "content_type": "video/mp4",
                "file_size": bad_size,
                "file_header_base64": b64(VALID_MP4_HEADER),
            },
        )
        assert res.status_code == 422
        assert res.json()["error"]["code"] == "invalid_file"


def test_rejects_unsupported_file_extension(client, auth_headers):
    response = client.post(
        "/api/recipes/upload-url",
        headers=auth_headers,
        json={
            "file_name": "notes.txt",
            "content_type": "video/mp4",
            "file_size": 1024,
            "file_header_base64": b64(VALID_MP4_HEADER),
        },
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "invalid_file"


def test_rejects_unsupported_content_type_and_extension_mismatch(client, auth_headers):
    bad_mime = client.post(
        "/api/recipes/upload-url",
        headers=auth_headers,
        json={
            "file_name": "cooking.mp4",
            "content_type": "application/octet-stream",
            "file_size": 1024,
            "file_header_base64": b64(VALID_MP4_HEADER),
        },
    )
    assert bad_mime.status_code == 422
    assert bad_mime.json()["error"]["code"] == "invalid_file"

    mismatch = client.post(
        "/api/recipes/upload-url",
        headers=auth_headers,
        json={
            "file_name": "cooking.mp4",
            "content_type": "audio/wav",
            "file_size": 1024,
            "file_header_base64": b64(VALID_MP4_HEADER),
        },
    )
    assert mismatch.status_code == 422
    assert "does not match" in mismatch.json()["detail"].lower()


def test_rejects_spoofed_file_content_magic_bytes(client, auth_headers):
    spoofed = client.post(
        "/api/recipes/upload-url",
        headers=auth_headers,
        json={
            "file_name": "fake_video.mp4",
            "content_type": "video/mp4",
            "file_size": 1024,
            "file_header_base64": b64(b"<html><body>not a video</body></html>"),
        },
    )
    assert spoofed.status_code == 422
    assert spoofed.json()["error"]["code"] == "invalid_file"


def test_rejects_oversized_file(client, auth_headers):
    response = client.post(
        "/api/recipes/upload-url",
        headers=auth_headers,
        json={
            "file_name": "huge_video.mp4",
            "content_type": "video/mp4",
            "file_size": 60 * 1024 * 1024,  # Exceeds 50 MB test limit
            "file_header_base64": b64(VALID_MP4_HEADER),
        },
    )
    assert response.status_code == 422
    assert "50 mb" in response.json()["detail"].lower()


def test_handles_s3_client_error_gracefully(client, test_settings, auth_headers):
    client.app.dependency_overrides[get_storage_service] = lambda: StorageService(
        settings=test_settings,
        s3_client=FakeS3Client(should_fail=True),
    )
    response = client.post(
        "/api/recipes/upload-url",
        headers=auth_headers,
        json={
            "file_name": "dosa.mp3",
            "content_type": "audio/mpeg",
            "file_size": 2048,
            "file_header_base64": b64(VALID_MP3_HEADER),
        },
    )
    assert response.status_code == 502
    assert response.json()["error"]["code"] == "storage_error"
