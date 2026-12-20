import json
import tempfile
import threading
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Optional
from uuid import UUID

from botocore.exceptions import BotoCoreError, ClientError

from app.core.logging import get_logger
from app.models.recipe import LanguageOption
from app.services.transcribe import TranscribeService, TranscriptionJobStatus

logger = get_logger(__name__)

_LANG = {LanguageOption.HINDI.value: "hi", LanguageOption.ENGLISH.value: "en"}

_model: Any = None
_model_lock = threading.Lock()
_executor = ThreadPoolExecutor(max_workers=1)   # CPU-heavy: process one recording at a time
_jobs: dict[str, dict[str, Any]] = {}           # job_name -> state
_jobs_lock = threading.Lock()


def _get_model(settings):
    global _model
    with _model_lock:
        if _model is None:
            from faster_whisper import WhisperModel

            _model = WhisperModel(
                settings.whisper_model_size,
                device=settings.whisper_device,
                compute_type=settings.whisper_compute_type,
            )
            logger.info(
                "Loaded local faster-whisper model",
                extra={
                    "model_size": settings.whisper_model_size,
                    "device": settings.whisper_device,
                    "compute_type": settings.whisper_compute_type,
                },
            )
        return _model


class WhisperTranscribeService(TranscribeService):
    """Same interface as TranscribeService, but transcribes locally with faster-whisper."""

    def start_transcription_job(
        self,
        *,
        recipe_id: UUID,
        video_s3_key: str,
        language: LanguageOption | str = LanguageOption.AUTOMATIC,
    ) -> str:
        job_name = f"andaaz-se-{recipe_id}"
        media_format = self._media_format_from_key(video_s3_key)
        lang_value = language.value if isinstance(language, LanguageOption) else str(language)

        with _jobs_lock:
            _jobs[job_name] = {"status": "QUEUED"}

        _executor.submit(
            self._run,
            job_name,
            recipe_id,
            video_s3_key,
            media_format,
            _LANG.get(lang_value),
        )
        logger.info("Queued local Whisper job", extra={"job_name": job_name, "language_mode": lang_value})
        return job_name

    def _run(
        self,
        job_name: str,
        recipe_id: UUID,
        video_s3_key: str,
        media_format: str,
        language: Optional[str],
    ) -> None:
        with _jobs_lock:
            _jobs[job_name] = {"status": "IN_PROGRESS"}

        try:
            s3 = self._get_s3_client()
            with tempfile.TemporaryDirectory() as tmp:
                path = f"{tmp}/media.{media_format}"
                s3.download_file(self._settings.s3_bucket_name, video_s3_key, path)
                model = _get_model(self._settings)
                segments, info = model.transcribe(path, language=language, vad_filter=True)
                text = " ".join(seg.text.strip() for seg in segments if seg.text and seg.text.strip())
                detected_lang = getattr(info, "language", None) or language

            payload = {
                "jobName": job_name,
                "status": "COMPLETED",
                "results": {
                    "transcripts": [{"transcript": text}],
                    "language_code": detected_lang,
                },
            }
            output_key = f"transcripts/{recipe_id}.json"
            s3.put_object(
                Bucket=self._settings.effective_transcribe_output_bucket,
                Key=output_key,
                Body=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
                ContentType="application/json",
                ServerSideEncryption="AES256",
            )
            with _jobs_lock:
                _jobs[job_name] = {"status": "COMPLETED", "language": detected_lang}
            logger.info(
                "Completed local Whisper job",
                extra={"job_name": job_name, "language_code": detected_lang},
            )
        except Exception as exc:
            logger.exception("Local Whisper job failed", extra={"job_name": job_name})
            with _jobs_lock:
                _jobs[job_name] = {"status": "FAILED", "error": str(exc) or "Transcription failed."}

    def get_job_status(self, job_name: str) -> TranscriptionJobStatus:
        recipe_id = job_name.removeprefix("andaaz-se-")
        key = f"transcripts/{recipe_id}.json"
        with _jobs_lock:
            state = dict(_jobs[job_name]) if job_name in _jobs else None

        if state is None:
            # After a process restart, only report COMPLETED if a non-empty transcript exists in S3
            try:
                head = self._get_s3_client().head_object(
                    Bucket=self._settings.effective_transcribe_output_bucket,
                    Key=key,
                )
                if head.get("ContentLength", 0) > 0:
                    return TranscriptionJobStatus(
                        job_name=job_name,
                        status="COMPLETED",
                        transcript_s3_key=key,
                    )
                return TranscriptionJobStatus(
                    job_name=job_name,
                    status="FAILED",
                    failure_reason="Transcript artifact in S3 is empty.",
                )
            except (ClientError, BotoCoreError):
                return TranscriptionJobStatus(
                    job_name=job_name,
                    status="FAILED",
                    failure_reason="Job not found (server may have restarted before completion).",
                )

        status = state["status"]
        return TranscriptionJobStatus(
            job_name=job_name,
            status=status,
            language_code=state.get("language"),
            transcript_s3_key=key if status == "COMPLETED" else None,
            failure_reason=state.get("error"),
        )
