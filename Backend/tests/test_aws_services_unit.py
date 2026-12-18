import io
import json
import logging
from datetime import datetime, timezone
from uuid import uuid4

import pytest
from botocore.exceptions import ClientError

from app.core.config import Settings
from app.core.exceptions import (
    BedrockServiceError,
    DatabaseServiceError,
    StorageServiceError,
    TranscribeServiceError,
)
from app.core.logging import (
    CloudWatchLogsHandler,
    JsonFormatter,
    recipe_id_ctx,
    request_id_ctx,
)
from app.models.recipe import LanguageOption, RecipeRecord, RecipeStatus
from app.repositories.dynamodb import DynamoDBRecipeRepository
from app.services.bedrock import BedrockService, ImageInput
from app.services.storage import StorageService
from app.services.transcribe import TranscribeService


def _client_error(code: str, operation: str = "TestOp", http_status: int = 400) -> ClientError:
    return ClientError(
        {
            "Error": {"Code": code, "Message": f"Simulated {code}"},
            "ResponseMetadata": {"HTTPStatusCode": http_status},
        },
        operation,
    )


# ---------------------------------------------------------------------------
# A. S3 Service Unit Tests
# ---------------------------------------------------------------------------


class _MockS3ForArtifacts:
    def __init__(self) -> None:
        self.objects: dict[tuple[str, str], dict] = {}
        self.put_calls: list[dict] = []

    def put_object(self, **kwargs) -> dict:
        self.put_calls.append(kwargs)
        self.objects[(kwargs["Bucket"], kwargs["Key"])] = {
            "Body": kwargs["Body"],
            "ContentType": kwargs["ContentType"],
        }
        return {"ETag": '"mock-etag"'}

    def head_object(self, Bucket: str, Key: str) -> dict:
        if (Bucket, Key) not in self.objects:
            raise _client_error("404", "HeadObject", http_status=404)
        return {"ContentLength": len(self.objects[(Bucket, Key)]["Body"])}

    def generate_presigned_url(self, ClientMethod: str, Params: dict, ExpiresIn: int) -> str:
        return f"https://s3.mock.local/{Params['Bucket']}/{Params['Key']}?X-Amz-Signature=secret"


def test_s3_upload_artifact_private_and_encrypted(test_settings: Settings):
    mock_s3 = _MockS3ForArtifacts()
    storage = StorageService(settings=test_settings, s3_client=mock_s3)

    key = storage.upload_artifact("artifacts/r1/recipe.json", '{"ok": true}')
    assert key == "artifacts/r1/recipe.json"
    assert mock_s3.put_calls[0]["ServerSideEncryption"] == "AES256"
    assert "ACL" not in mock_s3.put_calls[0]  # Bucket remains private
    assert storage.object_exists("artifacts/r1/recipe.json") is True
    assert storage.object_exists("artifacts/r1/missing.json") is False

    download_url = storage.generate_download_url("artifacts/r1/recipe.json", expires_in_seconds=120)
    assert "X-Amz-Signature=" in download_url


# ---------------------------------------------------------------------------
# B. Amazon Transcribe Service Unit Tests
# ---------------------------------------------------------------------------


class _MockTranscribeClient:
    def __init__(self, fail_once_with: str | None = None) -> None:
        self.fail_once_with = fail_once_with
        self.start_calls: list[dict] = []
        self.jobs: dict[str, dict] = {}

    def start_transcription_job(self, **kwargs) -> dict:
        if self.fail_once_with:
            code = self.fail_once_with
            self.fail_once_with = None
            raise _client_error(code, "StartTranscriptionJob")
        self.start_calls.append(kwargs)
        self.jobs[kwargs["TranscriptionJobName"]] = {
            "TranscriptionJobName": kwargs["TranscriptionJobName"],
            "TranscriptionJobStatus": "IN_PROGRESS",
            "LanguageCode": kwargs.get("LanguageCode", "hi-IN"),
        }
        return {"TranscriptionJob": self.jobs[kwargs["TranscriptionJobName"]]}

    def get_transcription_job(self, TranscriptionJobName: str) -> dict:
        if TranscriptionJobName not in self.jobs:
            raise _client_error("BadRequestException", "GetTranscriptionJob")
        return {"TranscriptionJob": self.jobs[TranscriptionJobName]}


class _MockTranscribeS3:
    def __init__(self, payload: bytes) -> None:
        self.payload = payload

    def get_object(self, Bucket: str, Key: str) -> dict:
        return {"Body": io.BytesIO(self.payload)}


def test_transcribe_languages_and_retry(test_settings: Settings):
    mock_tc = _MockTranscribeClient(fail_once_with="ThrottlingException")
    service = TranscribeService(
        settings=test_settings,
        transcribe_client=mock_tc,
        s3_client=_MockTranscribeS3(b'{"results": {"transcripts": [{"transcript": "namaste"}]}}'),
        sleep_fn=lambda _: None,
    )

    rid_hi = uuid4()
    job_hi = service.start_transcription_job(
        recipe_id=rid_hi,
        video_s3_key="recordings/u1/dal.mp4",
        language=LanguageOption.HINDI,
    )
    assert job_hi == f"andaaz-se-{rid_hi}"
    assert mock_tc.start_calls[0]["LanguageCode"] == "hi-IN"

    rid_auto = uuid4()
    service.start_transcription_job(
        recipe_id=rid_auto,
        video_s3_key="recordings/u1/dosa.mov",
        language=LanguageOption.AUTOMATIC,
    )
    assert mock_tc.start_calls[1]["IdentifyLanguage"] is True
    assert "hi-IN" in mock_tc.start_calls[1]["LanguageOptions"]

    # Simulate job completion & transcript retrieval
    mock_tc.jobs[job_hi]["TranscriptionJobStatus"] = "COMPLETED"
    mock_tc.jobs[job_hi]["Transcript"] = {
        "TranscriptFileUri": f"s3://{test_settings.effective_transcribe_output_bucket}/transcripts/{rid_hi}.json"
    }
    status = service.get_job_status(job_hi)
    assert status.status == "COMPLETED"
    assert status.transcript_s3_key == f"transcripts/{rid_hi}.json"

    transcript = service.get_transcription_json(status.transcript_s3_key)
    assert transcript["results"]["transcripts"][0]["transcript"] == "namaste"


def test_transcribe_failed_job_and_malformed_json(test_settings: Settings):
    mock_tc = _MockTranscribeClient()
    service = TranscribeService(
        settings=test_settings,
        transcribe_client=mock_tc,
        s3_client=_MockTranscribeS3(b"not-json"),
        sleep_fn=lambda _: None,
    )
    rid = uuid4()
    job = service.start_transcription_job(recipe_id=rid, video_s3_key="recordings/u1/a.wav")
    mock_tc.jobs[job]["TranscriptionJobStatus"] = "FAILED"
    mock_tc.jobs[job]["FailureReason"] = "Audio too noisy"

    status = service.get_job_status(job)
    assert status.status == "FAILED"
    assert status.failure_reason == "Audio too noisy"

    with pytest.raises(TranscribeServiceError):
        service.get_transcription_json(f"transcripts/{rid}.json")


# ---------------------------------------------------------------------------
# C. Amazon Bedrock Converse Service Unit Tests
# ---------------------------------------------------------------------------


class _MockBedrockControl:
    def __init__(self, modalities=("TEXT", "IMAGE"), lifecycle="ACTIVE") -> None:
        self.modalities = list(modalities)
        self.lifecycle = lifecycle

    def get_foundation_model(self, modelIdentifier: str) -> dict:
        return {
            "modelDetails": {
                "modelId": modelIdentifier,
                "inputModalities": self.modalities,
                "modelLifecycle": {"status": self.lifecycle},
            }
        }


class _MockBedrockRuntime:
    def __init__(self, response_text: str, throttle_once: bool = False) -> None:
        self.response_text = response_text
        self.throttle_once = throttle_once
        self.calls: list[dict] = []

    def converse(self, **kwargs) -> dict:
        if self.throttle_once:
            self.throttle_once = False
            raise _client_error("ThrottlingException", "Converse")
        self.calls.append(kwargs)
        return {
            "output": {"message": {"content": [{"text": self.response_text}]}},
            "stopReason": "end_turn",
            "usage": {"inputTokens": 120, "outputTokens": 45},
        }


def test_bedrock_requires_configured_model_id(test_settings: Settings):
    # test_settings has bedrock_model_id="" by default (never hardcoded)
    service = BedrockService(
        settings=test_settings,
        control_client=_MockBedrockControl(),
        runtime_client=_MockBedrockRuntime("{}"),
    )
    with pytest.raises(BedrockServiceError, match="BEDROCK_MODEL_ID"):
        service.verify_model_availability()


def test_bedrock_rejects_text_only_model(test_settings: Settings):
    cfg = test_settings.model_copy(update={"bedrock_model_id": "some.text-only-model"})
    service = BedrockService(
        settings=cfg,
        control_client=_MockBedrockControl(modalities=("TEXT",)),
        runtime_client=_MockBedrockRuntime("{}"),
    )
    with pytest.raises(BedrockServiceError, match="does not support image"):
        service.verify_model_availability()


def test_bedrock_converse_multimodal_retry_and_json_parse(test_settings: Settings):
    cfg = test_settings.model_copy(update={"bedrock_model_id": "anthropic.claude-test-vision"})
    runtime = _MockBedrockRuntime(
        response_text='```json\n{"recipe_name": "Dal Tadka", "steps": 3}\n```',
        throttle_once=True,
    )
    service = BedrockService(
        settings=cfg,
        control_client=_MockBedrockControl(modalities=("TEXT", "IMAGE")),
        runtime_client=runtime,
        sleep_fn=lambda _: None,
    )

    result = service.converse(
        prompt="Extract visual cues",
        system_prompt="You are a culinary analyst.",
        images=[ImageInput(format="jpg", data=b"\xff\xd8\xff\xe0")],
    )
    assert result.model_id == "anthropic.claude-test-vision"
    assert len(runtime.calls) == 1
    content = runtime.calls[0]["messages"][0]["content"]
    assert content[1]["image"]["format"] == "jpeg"

    parsed = service.parse_json_response(result.text)
    assert parsed == {"recipe_name": "Dal Tadka", "steps": 3}

    with pytest.raises(BedrockServiceError, match="not valid JSON"):
        service.parse_json_response("not json at all")


# ---------------------------------------------------------------------------
# D. DynamoDB Repository Unit Tests
# ---------------------------------------------------------------------------


class _MockDynamoTable:
    def __init__(self, fail_next: bool = False) -> None:
        self.items: dict[str, dict] = {}
        self.fail_next = fail_next

    def put_item(self, Item: dict, **kwargs) -> dict:
        if self.fail_next:
            raise _client_error("ProvisionedThroughputExceededException", "PutItem")
        self.items[Item["recipe_id"]] = Item
        return {}

    def get_item(self, Key: dict) -> dict:
        item = self.items.get(Key["recipe_id"])
        return {"Item": item} if item else {}

    def update_item(self, Key: dict, ExpressionAttributeValues: dict, **kwargs) -> dict:
        item = dict(self.items[Key["recipe_id"]])
        item["status"] = ExpressionAttributeValues[":status"]
        item["updated_at"] = ExpressionAttributeValues[":updated_at"]
        if ":err" in ExpressionAttributeValues:
            item["error_message"] = ExpressionAttributeValues[":err"]
        else:
            item.pop("error_message", None)
        self.items[Key["recipe_id"]] = item
        return {"Attributes": item}

    def query(self, **kwargs) -> dict:
        return {"Items": list(self.items.values())}

    def delete_item(self, Key: dict, **kwargs) -> dict:
        removed = self.items.pop(Key["recipe_id"], None)
        return {"Attributes": removed} if removed else {}


def test_dynamodb_repository_crud_and_error_handling():
    table = _MockDynamoTable()
    repo = DynamoDBRecipeRepository("andaaz_se_recipes", "ap-south-1", table=table)

    rec = RecipeRecord(
        user_id="u-dyn-1",
        recipe_name="Pesarattu",
        cook_name="Amma",
        language=LanguageOption.ENGLISH,
        video_s3_key="recordings/u-dyn-1/pesarattu.mp4",
    )
    repo.create(rec)
    fetched = repo.get(rec.recipe_id)
    assert fetched is not None
    assert fetched.recipe_name == "Pesarattu"

    updated = repo.update_status(rec.recipe_id, RecipeStatus.TRANSCRIBING)
    assert updated.status == "transcribing"

    listed = repo.list(user_id="u-dyn-1", search="pesar")
    assert len(listed) == 1

    assert repo.delete(rec.recipe_id) is True
    assert repo.get(rec.recipe_id) is None

    failing_repo = DynamoDBRecipeRepository(
        "andaaz_se_recipes", "ap-south-1", table=_MockDynamoTable(fail_next=True)
    )
    with pytest.raises(DatabaseServiceError):
        failing_repo.create(rec)


# ---------------------------------------------------------------------------
# E. CloudWatch & Sensitive Data Redaction Logging Tests
# ---------------------------------------------------------------------------


class _MockLogsClient:
    def __init__(self) -> None:
        self.events: list[dict] = []

    def create_log_group(self, logGroupName: str) -> dict:
        return {}

    def create_log_stream(self, logGroupName: str, logStreamName: str) -> dict:
        return {}

    def put_log_events(self, **kwargs) -> dict:
        self.events.extend(kwargs["logEvents"])
        return {"nextSequenceToken": "seq-2"}


def test_logging_includes_ids_and_redacts_secrets_and_presigned_urls():
    formatter = JsonFormatter()
    req_tok = request_id_ctx.set("req-abc-123")
    rec_tok = recipe_id_ctx.set("rec-xyz-789")
    try:
        record = logging.LogRecord(
            name="test.logger",
            level=logging.INFO,
            pathname=__file__,
            lineno=1,
            msg="Issued URL https://bucket.s3.amazonaws.com/key?X-Amz-Signature=supersecret",
            args=(),
            exc_info=None,
        )
        record.upload_url = "https://bucket.s3.amazonaws.com/key?X-Amz-Signature=supersecret"
        record.transcript_text = "Private family story"
        record.aws_secret_access_key = "AKIA-SECRET"

        rendered = json.loads(formatter.format(record))
        assert rendered["request_id"] == "req-abc-123"
        assert rendered["recipe_id"] == "rec-xyz-789"
        assert "supersecret" not in rendered["message"]
        assert "[REDACTED_PRESIGNED_URL]" in rendered["message"]
        assert rendered["upload_url"] == "[REDACTED]"
        assert rendered["transcript_text"] == "[REDACTED]"
        assert rendered["aws_secret_access_key"] == "[REDACTED]"
    finally:
        request_id_ctx.reset(req_tok)
        recipe_id_ctx.reset(rec_tok)


def test_cloudwatch_handler_emits_formatted_events():
    mock_logs = _MockLogsClient()
    handler = CloudWatchLogsHandler(
        log_group="/andaaz-se/test",
        log_stream="unit",
        region_name="ap-south-1",
        logs_client=mock_logs,
    )
    handler.setFormatter(JsonFormatter())
    record = logging.LogRecord(
        name="cw.test",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg="CloudWatch test event",
        args=(),
        exc_info=None,
    )
    handler.emit(record)
    assert len(mock_logs.events) == 1
    assert "CloudWatch test event" in mock_logs.events[0]["message"]
