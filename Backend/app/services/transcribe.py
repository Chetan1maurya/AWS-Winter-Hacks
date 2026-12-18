import json
import time
from dataclasses import dataclass
from typing import Any, Callable, Optional
from urllib.parse import urlparse
from uuid import UUID

import boto3
from botocore.exceptions import BotoCoreError, ClientError

from app.core.config import Settings
from app.core.exceptions import TranscribeServiceError
from app.core.logging import get_logger
from app.models.recipe import LanguageOption

logger = get_logger(__name__)

_TRANSIENT_TRANSCRIBE_ERRORS = {
    "LimitExceededException",
    "ThrottlingException",
    "InternalFailureException",
    "ServiceUnavailable",
}

_LANGUAGE_CODE_MAP: dict[str, str] = {
    LanguageOption.HINDI.value: "hi-IN",
    LanguageOption.ENGLISH.value: "en-IN",
}


@dataclass(frozen=True)
class TranscriptionJobStatus:
    job_name: str
    status: str  # QUEUED | IN_PROGRESS | COMPLETED | FAILED
    language_code: Optional[str] = None
    transcript_s3_key: Optional[str] = None
    failure_reason: Optional[str] = None


class TranscribeService:
    """Manages asynchronous Amazon Transcribe jobs and transcript retrieval."""

    def __init__(
        self,
        settings: Settings,
        transcribe_client: Optional[Any] = None,
        s3_client: Optional[Any] = None,
        max_retries: int = 3,
        sleep_fn: Callable[[float], None] = time.sleep,
    ) -> None:
        self._settings = settings
        self._transcribe_client = transcribe_client
        self._s3_client = s3_client
        self._max_retries = max_retries
        self._sleep = sleep_fn

    def _get_transcribe_client(self) -> Any:
        if self._transcribe_client is None:
            self._transcribe_client = boto3.client(
                "transcribe",
                region_name=self._settings.aws_region,
            )
        return self._transcribe_client

    def _get_s3_client(self) -> Any:
        if self._s3_client is None:
            self._s3_client = boto3.client(
                "s3",
                region_name=self._settings.aws_region,
            )
        return self._s3_client

    def _call_with_retry(self, fn: Callable[[], Any], operation: str) -> Any:
        attempt = 0
        while True:
            try:
                return fn()
            except ClientError as exc:
                code = exc.response.get("Error", {}).get("Code", "")
                if code in _TRANSIENT_TRANSCRIBE_ERRORS and attempt < self._max_retries:
                    attempt += 1
                    delay = 0.5 * (2 ** (attempt - 1))
                    logger.warning(
                        "Transient Amazon Transcribe error; retrying",
                        extra={"operation": operation, "aws_error_code": code, "attempt": attempt},
                    )
                    self._sleep(delay)
                    continue
                logger.error(
                    "Amazon Transcribe API error",
                    extra={"operation": operation, "aws_error_code": code},
                )
                raise TranscribeServiceError(f"Amazon Transcribe {operation} failed ({code}).") from exc
            except BotoCoreError as exc:
                if attempt < self._max_retries:
                    attempt += 1
                    self._sleep(0.5 * (2 ** (attempt - 1)))
                    continue
                logger.error("Amazon Transcribe connection error", extra={"operation": operation})
                raise TranscribeServiceError(f"Amazon Transcribe {operation} failed.") from exc

    @staticmethod
    def _media_format_from_key(s3_key: str) -> str:
        ext = s3_key.rsplit(".", 1)[-1].lower() if "." in s3_key else ""
        if ext in {"mp4", "mov", "mp3", "wav"}:
            return ext
        raise TranscribeServiceError(f"Unsupported media format for Transcribe: '{ext}'.")

    def start_transcription_job(
        self,
        *,
        recipe_id: UUID,
        video_s3_key: str,
        language: LanguageOption | str = LanguageOption.AUTOMATIC,
    ) -> str:
        """Start an asynchronous Amazon Transcribe job for Hindi, English, or multilingual audio."""
        job_name = f"andaaz-se-{recipe_id}"
        media_format = self._media_format_from_key(video_s3_key)
        media_uri = f"s3://{self._settings.s3_bucket_name}/{video_s3_key}"
        output_bucket = self._settings.effective_transcribe_output_bucket
        output_key = f"transcripts/{recipe_id}.json"

        lang_value = language.value if isinstance(language, LanguageOption) else str(language)

        params: dict[str, Any] = {
            "TranscriptionJobName": job_name,
            "Media": {"MediaFileUri": media_uri},
            "MediaFormat": media_format,
            "OutputBucketName": output_bucket,
            "OutputKey": output_key,
        }

        if lang_value in _LANGUAGE_CODE_MAP:
            params["LanguageCode"] = _LANGUAGE_CODE_MAP[lang_value]
        else:
            # Multilingual / automatic identification across Hindi, Indian English, and US English
            params["IdentifyLanguage"] = True
            params["LanguageOptions"] = ["hi-IN", "en-IN", "en-US"]

        client = self._get_transcribe_client()
        self._call_with_retry(
            lambda: client.start_transcription_job(**params),
            operation="start_transcription_job",
        )

        logger.info(
            "Started Amazon Transcribe job",
            extra={
                "recipe_id": str(recipe_id),
                "job_name": job_name,
                "language_mode": lang_value,
            },
        )
        return job_name

    def get_job_status(self, job_name: str) -> TranscriptionJobStatus:
        """Retrieve the current status of an Amazon Transcribe job."""
        client = self._get_transcribe_client()
        response = self._call_with_retry(
            lambda: client.get_transcription_job(TranscriptionJobName=job_name),
            operation="get_transcription_job",
        )
        job = response["TranscriptionJob"]
        status = job["TranscriptionJobStatus"]
        transcript_uri = job.get("Transcript", {}).get("TranscriptFileUri")
        transcript_key = None
        if transcript_uri:
            parsed = urlparse(transcript_uri)
            # Supports s3://bucket/key and https://s3.region.amazonaws.com/bucket/key
            if parsed.scheme == "s3":
                transcript_key = parsed.path.lstrip("/")
            else:
                parts = parsed.path.lstrip("/").split("/", 1)
                transcript_key = parts[1] if len(parts) == 2 else parts[0]

        if status == "FAILED":
            logger.error(
                "Amazon Transcribe job failed",
                extra={"job_name": job_name, "failure_reason": job.get("FailureReason")},
            )

        return TranscriptionJobStatus(
            job_name=job_name,
            status=status,
            language_code=job.get("LanguageCode") or job.get("IdentifiedLanguageScore") and job.get("LanguageCode"),
            transcript_s3_key=transcript_key,
            failure_reason=job.get("FailureReason"),
        )

    def get_transcription_json(self, transcript_s3_key: str) -> dict[str, Any]:
        """Download and parse the private Amazon Transcribe JSON output from S3."""
        output_bucket = self._settings.effective_transcribe_output_bucket
        s3_client = self._get_s3_client()
        try:
            obj = s3_client.get_object(Bucket=output_bucket, Key=transcript_s3_key)
            raw_bytes = obj["Body"].read()
            parsed = json.loads(raw_bytes.decode("utf-8"))
            logger.info(
                "Retrieved transcription JSON from S3",
                extra={"transcript_s3_key": transcript_s3_key},
            )
            return parsed
        except (ClientError, BotoCoreError) as exc:
            logger.error(
                "Failed to fetch transcription JSON from S3",
                extra={"transcript_s3_key": transcript_s3_key},
            )
            raise TranscribeServiceError("Could not retrieve transcription output.") from exc
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            logger.error(
                "Malformed transcription JSON in S3",
                extra={"transcript_s3_key": transcript_s3_key},
            )
            raise TranscribeServiceError("Transcription output JSON is malformed.") from exc
