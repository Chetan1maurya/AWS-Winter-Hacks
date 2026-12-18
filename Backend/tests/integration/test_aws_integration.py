import os
from uuid import uuid4

import pytest

from app.core.config import get_settings
from app.models.recipe import LanguageOption, RecipeRecord, UploadUrlRequest
from app.repositories.dynamodb import DynamoDBRecipeRepository
from app.services.bedrock import BedrockService
from app.services.storage import StorageService
from app.services.transcribe import TranscribeService
from tests.conftest import VALID_MP4_HEADER, b64

RUN_REAL_AWS = os.getenv("RUN_AWS_INTEGRATION_TESTS") == "1"

pytestmark = [
    pytest.mark.aws_integration,
    pytest.mark.skipif(
        not RUN_REAL_AWS,
        reason="Set RUN_AWS_INTEGRATION_TESTS=1 to run against the real AWS account.",
    ),
]


def test_real_s3_upload_exists_download_and_presign():
    settings = get_settings()
    storage = StorageService(settings=settings)

    key = f"integration-tests/{uuid4()}/artifact.json"
    storage.upload_artifact(key, '{"integration": true}')
    assert storage.object_exists(key) is True

    download_url = storage.generate_download_url(key, expires_in_seconds=60)
    assert download_url.startswith("https://")

    upload_res = storage.create_presigned_upload(
        UploadUrlRequest(
            file_name="probe.mp4",
            content_type="video/mp4",
            file_size=1024,
            file_header_base64=b64(VALID_MP4_HEADER),
        ),
        user_id="aws-integration-user",
    )
    assert upload_res.upload_url and upload_res.upload_url.startswith("https://")


def test_real_dynamodb_create_get_list_delete():
    settings = get_settings()
    repo = DynamoDBRecipeRepository(
        table_name=settings.dynamodb_table_name,
        region_name=settings.aws_region,
        user_index_name=settings.dynamodb_user_index_name,
    )

    record = RecipeRecord(
        user_id="aws-integration-user",
        recipe_name="Integration Test Upma",
        cook_name="Test Cook",
        language=LanguageOption.ENGLISH,
        video_s3_key="recordings/aws-integration-user/upma.mp4",
    )
    repo.create(record)
    try:
        fetched = repo.get(record.recipe_id)
        assert fetched is not None
        assert fetched.recipe_name == "Integration Test Upma"
    finally:
        assert repo.delete(record.recipe_id) is True


def test_real_bedrock_model_availability_and_converse():
    settings = get_settings()
    bedrock = BedrockService(settings=settings)
    details = bedrock.verify_model_availability()
    assert "IMAGE" in details.get("inputModalities", [])

    result = bedrock.converse(
        prompt='Respond strictly with valid JSON: {"status": "ok"}',
        max_tokens=64,
        temperature=0.0,
    )
    parsed = bedrock.parse_json_response(result.text)
    assert parsed.get("status") == "ok"


def test_real_transcribe_client_connectivity():
    settings = get_settings()
    transcribe = TranscribeService(settings=settings)
    client = transcribe._get_transcribe_client()
    response = client.list_transcription_jobs(MaxResults=1)
    assert "TranscriptionJobSummaries" in response
