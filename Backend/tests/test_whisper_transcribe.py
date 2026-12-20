import io
import json
import sys
import threading
import types
from dataclasses import dataclass
from pathlib import Path
from uuid import uuid4

import pytest
from botocore.exceptions import ClientError

from app.api.dependencies import get_transcribe_service
from app.core.config import Settings
from app.models.recipe import LanguageOption
from app.services import whisper_transcribe
from app.services.transcribe import TranscribeService
from app.services.whisper_transcribe import WhisperTranscribeService


@dataclass
class _FakeSegment:
    text: str


@dataclass
class _FakeInfo:
    language: str


class _MockWhisperModel:
    init_calls: list[tuple[str, str, str]] = []
    transcribe_calls: list[dict] = []
    should_fail: bool = False
    detected_language: str = "hi"
    transcript_text: str = "Tel garam karein aur jeera daalein."

    def __init__(self, model_size: str, device: str, compute_type: str) -> None:
        _MockWhisperModel.init_calls.append((model_size, device, compute_type))

    def transcribe(self, path: str, language=None, vad_filter: bool = True):
        if _MockWhisperModel.should_fail:
            raise RuntimeError("Simulated Whisper decoding failure")
        _MockWhisperModel.transcribe_calls.append(
            {"path": path, "language": language, "vad_filter": vad_filter}
        )
        return (
            [_FakeSegment(self.transcript_text)],
            _FakeInfo(language=language or self.detected_language),
        )


class _MockWhisperS3:
    def __init__(self, fail_download: bool = False) -> None:
        self.fail_download = fail_download
        self.downloads: list[tuple[str, str, str]] = []
        self.uploads: dict[tuple[str, str], dict] = {}

    def download_file(self, bucket: str, key: str, filename: str) -> None:
        if self.fail_download:
            raise ClientError(
                {"Error": {"Code": "NoSuchKey", "Message": "Missing media"}},
                "GetObject",
            )
        self.downloads.append((bucket, key, filename))
        Path(filename).write_bytes(b"mock-media-bytes")

    def put_object(self, **kwargs) -> dict:
        self.uploads[(kwargs["Bucket"], kwargs["Key"])] = kwargs
        return {"ETag": '"mock-etag"'}

    def get_object(self, Bucket: str, Key: str) -> dict:
        if (Bucket, Key) not in self.uploads:
            raise ClientError({"Error": {"Code": "NoSuchKey", "Message": "Not found"}}, "GetObject")
        return {"Body": io.BytesIO(self.uploads[(Bucket, Key)]["Body"])}

    def head_object(self, Bucket: str, Key: str) -> dict:
        if (Bucket, Key) not in self.uploads:
            raise ClientError({"Error": {"Code": "404", "Message": "Not found"}}, "HeadObject")
        return {"ContentLength": len(self.uploads[(Bucket, Key)]["Body"])}


@pytest.fixture(autouse=True)
def _reset_whisper_globals(monkeypatch):
    _MockWhisperModel.init_calls = []
    _MockWhisperModel.transcribe_calls = []
    _MockWhisperModel.should_fail = False
    _MockWhisperModel.detected_language = "hi"
    _MockWhisperModel.transcript_text = "Tel garam karein aur jeera daalein."

    monkeypatch.setattr(whisper_transcribe, "_model", None)
    with whisper_transcribe._jobs_lock:
        whisper_transcribe._jobs.clear()

    fake_module = types.ModuleType("faster_whisper")
    fake_module.WhisperModel = _MockWhisperModel
    monkeypatch.setitem(sys.modules, "faster_whisper", fake_module)
    yield


def test_dependency_injection_returns_whisper_by_default():
    default_settings = Settings(app_env="test")
    assert default_settings.transcribe_backend == "whisper"
    assert default_settings.whisper_model_size == "base"
    assert default_settings.whisper_device == "cpu"
    assert default_settings.whisper_compute_type == "int8"

    svc = get_transcribe_service(default_settings)
    assert isinstance(svc, WhisperTranscribeService)

    aws_settings = Settings(app_env="test", transcribe_backend="aws")
    aws_svc = get_transcribe_service(aws_settings)
    assert type(aws_svc) is TranscribeService


def test_whisper_model_loads_lazily_and_thread_safely(test_settings):
    models = []
    errors = []

    def load_worker():
        try:
            models.append(whisper_transcribe._get_model(test_settings))
        except Exception as exc:
            errors.append(exc)

    threads = [threading.Thread(target=load_worker) for _ in range(5)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert not errors
    assert len(_MockWhisperModel.init_calls) == 1
    assert _MockWhisperModel.init_calls[0] == ("base", "cpu", "int8")
    assert all(m is models[0] for m in models)


def test_whisper_hindi_english_and_auto_detection(test_settings):
    s3 = _MockWhisperS3()
    svc = WhisperTranscribeService(settings=test_settings, s3_client=s3)

    # Hindi
    rid_hi = uuid4()
    job_hi = f"andaaz-se-{rid_hi}"
    svc._run(job_hi, rid_hi, "recordings/u1/hi.mp4", "mp4", "hi")
    assert _MockWhisperModel.transcribe_calls[0]["language"] == "hi"
    status_hi = svc.get_job_status(job_hi)
    assert status_hi.status == "COMPLETED"
    assert status_hi.language_code == "hi"

    # English
    rid_en = uuid4()
    job_en = f"andaaz-se-{rid_en}"
    _MockWhisperModel.transcript_text = "Heat oil and add cumin seeds."
    svc._run(job_en, rid_en, "recordings/u1/en.mp4", "mp4", "en")
    assert _MockWhisperModel.transcribe_calls[1]["language"] == "en"
    assert svc.get_job_status(job_en).language_code == "en"

    # Automatic detection (language=None)
    rid_auto = uuid4()
    job_auto = f"andaaz-se-{rid_auto}"
    _MockWhisperModel.detected_language = "hi"
    svc._run(job_auto, rid_auto, "recordings/u1/auto.mp3", "mp3", None)
    assert _MockWhisperModel.transcribe_calls[2]["language"] is None

    # Verify S3 download & encrypted JSON upload + get_transcription_json
    assert s3.downloads[0][0] == test_settings.s3_bucket_name
    out_key = f"transcripts/{rid_auto}.json"
    uploaded = s3.uploads[(test_settings.effective_transcribe_output_bucket, out_key)]
    assert uploaded["ServerSideEncryption"] == "AES256"
    parsed = svc.get_transcription_json(out_key)
    assert parsed["results"]["language_code"] == "hi"


def test_whisper_job_status_lifecycle_and_restart_handling(test_settings, monkeypatch):
    s3 = _MockWhisperS3()
    svc = WhisperTranscribeService(settings=test_settings, s3_client=s3)

    submitted = []
    monkeypatch.setattr(
        whisper_transcribe._executor,
        "submit",
        lambda fn, *args: submitted.append((fn, args)),
    )

    rid = uuid4()
    job_name = svc.start_transcription_job(
        recipe_id=rid,
        video_s3_key="recordings/u1/dal.mp4",
        language=LanguageOption.HINDI,
    )
    assert len(submitted) == 1
    assert svc.get_job_status(job_name).status == "QUEUED"

    # Simulate worker setting IN_PROGRESS
    with whisper_transcribe._jobs_lock:
        whisper_transcribe._jobs[job_name] = {"status": "IN_PROGRESS"}
    assert svc.get_job_status(job_name).status == "IN_PROGRESS"

    # Execute queued worker -> COMPLETED
    fn, args = submitted[0]
    fn(*args)
    completed = svc.get_job_status(job_name)
    assert completed.status == "COMPLETED"
    assert completed.transcript_s3_key == f"transcripts/{rid}.json"

    # Simulate server restart: in-memory _jobs cleared, S3 still has non-empty transcript
    with whisper_transcribe._jobs_lock:
        whisper_transcribe._jobs.clear()
    restarted_ok = svc.get_job_status(job_name)
    assert restarted_ok.status == "COMPLETED"

    # Unknown / unfinished job after restart must return FAILED, never COMPLETED
    missing_status = svc.get_job_status(f"andaaz-se-{uuid4()}")
    assert missing_status.status == "FAILED"
    assert "restarted" in (missing_status.failure_reason or "").lower()


def test_whisper_error_handling_for_s3_and_model_failures(test_settings):
    # S3 download failure
    svc_bad_s3 = WhisperTranscribeService(
        settings=test_settings,
        s3_client=_MockWhisperS3(fail_download=True),
    )
    rid1 = uuid4()
    job1 = f"andaaz-se-{rid1}"
    svc_bad_s3._run(job1, rid1, "recordings/u1/missing.mp4", "mp4", "hi")
    st1 = svc_bad_s3.get_job_status(job1)
    assert st1.status == "FAILED"
    assert st1.transcript_s3_key is None
    assert "Missing media" in (st1.failure_reason or "")

    # Whisper transcription failure
    _MockWhisperModel.should_fail = True
    svc_bad_model = WhisperTranscribeService(
        settings=test_settings,
        s3_client=_MockWhisperS3(),
    )
    rid2 = uuid4()
    job2 = f"andaaz-se-{rid2}"
    svc_bad_model._run(job2, rid2, "recordings/u1/corrupt.mp4", "mp4", None)
    st2 = svc_bad_model.get_job_status(job2)
    assert st2.status == "FAILED"
    assert "Simulated Whisper decoding failure" in (st2.failure_reason or "")
