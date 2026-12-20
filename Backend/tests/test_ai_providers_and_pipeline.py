import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from uuid import UUID

import pytest

from app.ai.base import AITextResponse, GeneratedRecipePayload, VideoFrameInput
from app.ai.factory import _cached_provider, create_ai_provider
from app.ai.providers.bedrock import BedrockProvider
from app.ai.providers.gemini import GeminiProvider
from app.api.dependencies import get_ai_provider, get_video_processing_service
from app.core.config import Settings
from app.core.exceptions import AIConfigurationError, AIProviderError
from app.models.recipe import CreateRecipeRequest, LanguageOption, RecipeStatus, RecipeVisibility
from app.repositories.local import LocalRecipeRepository
from app.services.bedrock import BedrockService
from app.services.recipe_service import RecipeService
from app.services.storage import StorageService
from app.services.transcribe import TranscriptionJobStatus
from app.services.video_processing import VideoProcessingService
from tests.conftest import FakeS3Client, auth_headers_for


@pytest.fixture(autouse=True)
def _clear_provider_cache():
    _cached_provider.cache_clear()
    yield
    _cached_provider.cache_clear()


# ---------------------------------------------------------------------------
# Mock SDK Clients for Gemini & Bedrock
# ---------------------------------------------------------------------------


@dataclass
class _FakeUsageMeta:
    prompt_token_count: int = 100
    candidates_token_count: int = 50
    total_token_count: int = 150


@dataclass
class _FakeGeminiResponse:
    text: str
    usage_metadata: _FakeUsageMeta = field(default_factory=_FakeUsageMeta)


class _FakeGeminiModels:
    def __init__(self, response_text: str, error: Exception | None = None) -> None:
        self.response_text = response_text
        self.error = error
        self.calls: list[dict[str, Any]] = []

    def generate_content(self, **kwargs):
        if self.error:
            raise self.error
        self.calls.append(kwargs)
        return _FakeGeminiResponse(text=self.response_text)


class _FakeGeminiClient:
    def __init__(self, response_text: str, error: Exception | None = None) -> None:
        self.models = _FakeGeminiModels(response_text, error=error)


class _FakeBedrockControl:
    def get_foundation_model(self, modelIdentifier: str) -> dict:
        return {
            "modelDetails": {
                "modelId": modelIdentifier,
                "inputModalities": ["TEXT", "IMAGE"],
                "modelLifecycle": {"status": "ACTIVE"},
            }
        }


class _FakeBedrockRuntime:
    def __init__(self, response_text: str, error: Exception | None = None) -> None:
        self.response_text = response_text
        self.error = error

    def converse(self, **kwargs) -> dict:
        if self.error:
            raise self.error
        return {
            "output": {"message": {"content": [{"text": self.response_text}]}},
            "stopReason": "end_turn",
            "usage": {"inputTokens": 90, "outputTokens": 40},
        }


_SAMPLE_RECIPE_JSON = json.dumps(
    {
        "recipe_name": "Nani's Jeera Aloo",
        "description": "Quick homestyle cumin potatoes.",
        "prep_time": "10 mins",
        "cook_time": "15 mins",
        "ingredients": [
            {"name": "Boiled potatoes", "quantity": "4 medium", "notes": "Cubed"},
            {"name": "Cumin seeds", "quantity": "1 tsp", "notes": ""},
        ],
        "steps": [
            {
                "step_number": 1,
                "title": "Temper cumin",
                "description": "Crackle cumin seeds in hot oil.",
                "timestamp": "00:15",
                "visual_cue": "Seeds turn golden and fragrant.",
            }
        ],
        "visual_cues": [{"timestamp": "00:15", "cue": "Golden sizzling cumin"}],
        "traditional_tips": ["Do not over-stir boiled potatoes so edges stay crisp."],
        "missing_information": ["Salt was added andaaz se."],
    }
)


# ---------------------------------------------------------------------------
# 1–5. Factory, Initialization, Configuration & Missing Credentials Tests
# ---------------------------------------------------------------------------


def test_factory_selects_gemini_without_requiring_bedrock_config():
    settings = Settings(
        app_env="test",
        ai_provider="gemini",
        gemini_api_key="test-gemini-key",
        gemini_model="gemini-3.5-flash-lite",
        bedrock_model_id="",  # Not needed when Gemini is selected
    )
    provider = create_ai_provider(settings)
    assert isinstance(provider, GeminiProvider)
    assert provider.provider_name == "gemini"
    assert get_ai_provider(settings) is provider


def test_factory_selects_bedrock_without_requiring_gemini_key():
    settings = Settings(
        app_env="test",
        ai_provider="bedrock",
        gemini_api_key="",  # Not needed when Bedrock is selected
        bedrock_model_id="anthropic.claude-3-5-sonnet-20241022-v2:0",
    )
    provider = create_ai_provider(settings)
    assert isinstance(provider, BedrockProvider)
    assert provider.provider_name == "bedrock"


def test_factory_rejects_invalid_provider_and_missing_credentials():
    with pytest.raises(AIConfigurationError, match="Unsupported AI_PROVIDER"):
        create_ai_provider(Settings(app_env="test", ai_provider="openai"))

    with pytest.raises(AIConfigurationError, match="GEMINI_API_KEY"):
        create_ai_provider(Settings(app_env="test", ai_provider="gemini", gemini_api_key=""))

    with pytest.raises(AIConfigurationError, match="BEDROCK_MODEL_ID"):
        create_ai_provider(Settings(app_env="test", ai_provider="bedrock", bedrock_model_id=""))


# ---------------------------------------------------------------------------
# 6–9. Mocked Text, Structured Recipe, Malformed JSON & Failure Handling
# ---------------------------------------------------------------------------


def test_gemini_provider_text_and_structured_recipe():
    settings = Settings(
        app_env="test",
        ai_provider="gemini",
        gemini_api_key="test-key",
        gemini_model="gemini-3.5-flash-lite",
    )
    fake_client = _FakeGeminiClient(_SAMPLE_RECIPE_JSON)
    provider = GeminiProvider(settings=settings, client=fake_client)

    text_res = provider.generate_text(
        prompt="Summarize",
        images=[VideoFrameInput(timestamp="00:15", format="jpeg", data=b"\xff\xd8\xff")],
    )
    assert isinstance(text_res, AITextResponse)
    assert text_res.provider == "gemini"
    assert text_res.model == "gemini-3.5-flash-lite"

    structured = provider.generate_structured_recipe(
        recipe_name="Jeera Aloo",
        cook_name="Nani",
        language="Hindi",
        transcript_text="Tel mein jeera daalein.",
        frames=[VideoFrameInput(timestamp="00:15", format="jpeg", data=b"\xff\xd8\xff")],
    )
    assert isinstance(structured, GeneratedRecipePayload)
    assert structured.recipe_name == "Nani's Jeera Aloo"
    assert len(structured.ingredients) == 2
    assert structured.steps[0].timestamp == "00:15"
    assert structured.missing_information == ["Salt was added andaaz se."]


def test_bedrock_provider_produces_identical_structured_output():
    settings = Settings(
        app_env="test",
        ai_provider="bedrock",
        bedrock_model_id="anthropic.claude-test-vision",
    )
    bedrock_svc = BedrockService(
        settings=settings,
        control_client=_FakeBedrockControl(),
        runtime_client=_FakeBedrockRuntime(_SAMPLE_RECIPE_JSON),
    )
    provider = BedrockProvider(settings=settings, bedrock_service=bedrock_svc)

    structured = provider.generate_structured_recipe(
        recipe_name="Jeera Aloo",
        cook_name="Nani",
        language="Hindi",
        transcript_text="Tel mein jeera daalein.",
        frames=[VideoFrameInput(timestamp="00:15", format="jpeg", data=b"\xff\xd8\xff")],
    )
    assert isinstance(structured, GeneratedRecipePayload)
    assert structured.recipe_name == "Nani's Jeera Aloo"
    assert structured.traditional_tips == ["Do not over-stir boiled potatoes so edges stay crisp."]


def test_gemini_handles_malformed_json_empty_response_and_api_failures():
    settings = Settings(app_env="test", ai_provider="gemini", gemini_api_key="test-key")

    bad_json_provider = GeminiProvider(
        settings=settings,
        client=_FakeGeminiClient("not valid json {{{"),
    )
    with pytest.raises(AIProviderError, match="malformed JSON"):
        bad_json_provider.generate_structured_recipe(
            recipe_name="Chai",
            cook_name="Papa",
            language="Hindi",
            transcript_text="...",
        )

    empty_provider = GeminiProvider(settings=settings, client=_FakeGeminiClient("   "))
    with pytest.raises(AIProviderError, match="empty response"):
        empty_provider.generate_text(prompt="Hello")

    timeout_provider = GeminiProvider(
        settings=settings,
        client=_FakeGeminiClient("", error=TimeoutError("deadline exceeded")),
    )
    with pytest.raises(AIProviderError, match="timed out"):
        timeout_provider.generate_text(prompt="Hello")


# ---------------------------------------------------------------------------
# 10–12. End-to-End VideoProcessingService Pipeline & API Integration
# ---------------------------------------------------------------------------


class _StubTranscribeService:
    def __init__(self, should_fail: bool = False) -> None:
        self.should_fail = should_fail

    def start_transcription_job(self, *, recipe_id: UUID, video_s3_key: str, language: Any) -> str:
        return f"andaaz-se-{recipe_id}"

    def get_job_status(self, job_name: str) -> TranscriptionJobStatus:
        if self.should_fail:
            return TranscriptionJobStatus(
                job_name=job_name,
                status="FAILED",
                failure_reason="Whisper failed on corrupt audio",
            )
        rid = job_name.removeprefix("andaaz-se-")
        return TranscriptionJobStatus(
            job_name=job_name,
            status="COMPLETED",
            language_code="hi",
            transcript_s3_key=f"transcripts/{rid}.json",
        )

    def get_transcription_json(self, transcript_s3_key: str) -> dict:
        return {"results": {"transcripts": [{"transcript": "Tel garam karein aur jeera daalein."}]}}


class _StubStorageForPipeline(StorageService):
    def download_file(self, s3_key: str, destination_path: str, *, bucket=None) -> str:
        Path(destination_path).write_bytes(b"\x00\x00\x00\x20ftypisom")
        return destination_path


def test_video_processing_pipeline_transitions_and_persists_recipe(tmp_path):
    settings = Settings(
        app_env="test",
        ai_provider="gemini",
        gemini_api_key="test-key",
        local_storage_path=str(tmp_path / "recipes.json"),
    )
    repo = LocalRecipeRepository(storage_path=settings.local_storage_path)
    recipe_svc = RecipeService(repository=repo)

    created = recipe_svc.create_recipe_job(
        CreateRecipeRequest(
            recipe_name="Jeera Aloo",
            cook_name="Nani",
            language=LanguageOption.HINDI,
            visibility=RecipeVisibility.PRIVATE,
            video_s3_key="recordings/user-1/jeera_aloo.mp4",
        ),
        user_id="user-1",
    )
    assert created.status == RecipeStatus.UPLOADED

    gemini = GeminiProvider(settings=settings, client=_FakeGeminiClient(_SAMPLE_RECIPE_JSON))
    processor = VideoProcessingService(
        recipe_service=recipe_svc,
        storage_service=_StubStorageForPipeline(settings=settings, s3_client=FakeS3Client()),
        transcribe_service=_StubTranscribeService(),
        ai_provider=gemini,
        frame_extractor=lambda _p, _d: [
            VideoFrameInput(timestamp="00:15", format="jpeg", data=b"\xff\xd8\xff")
        ],
        sleep_fn=lambda _: None,
    )

    result = processor.process_recipe(created.recipe_id)
    assert result.status == RecipeStatus.REVIEW
    assert result.user_id == "user-1"
    assert result.visibility == "private"
    assert result.transcript_text == "Tel garam karein aur jeera daalein."
    assert len(result.ingredients) == 2
    assert result.steps[0].timestamp == "00:15"

    persisted = repo.get(created.recipe_id)
    assert persisted is not None
    assert persisted.status == RecipeStatus.REVIEW


def test_video_processing_pipeline_marks_failed_on_error(tmp_path):
    settings = Settings(
        app_env="test",
        ai_provider="gemini",
        gemini_api_key="test-key",
        local_storage_path=str(tmp_path / "recipes.json"),
    )
    repo = LocalRecipeRepository(storage_path=settings.local_storage_path)
    recipe_svc = RecipeService(repository=repo)
    created = recipe_svc.create_recipe_job(
        CreateRecipeRequest(
            recipe_name="Broken Dish",
            cook_name="Nani",
            video_s3_key="recordings/user-1/broken.mp4",
        ),
        user_id="user-1",
    )

    gemini = GeminiProvider(settings=settings, client=_FakeGeminiClient(_SAMPLE_RECIPE_JSON))
    processor = VideoProcessingService(
        recipe_service=recipe_svc,
        storage_service=_StubStorageForPipeline(settings=settings, s3_client=FakeS3Client()),
        transcribe_service=_StubTranscribeService(should_fail=True),
        ai_provider=gemini,
        sleep_fn=lambda _: None,
    )

    with pytest.raises(Exception, match="Whisper failed on corrupt audio"):
        processor.process_recipe(created.recipe_id)

    failed_record = repo.get(created.recipe_id)
    assert failed_record is not None
    assert failed_record.status == RecipeStatus.FAILED
    assert "Whisper failed on corrupt audio" in (failed_record.error_message or "")


def test_post_recipes_endpoint_triggers_background_processing(client, repo, test_settings):
    gemini = GeminiProvider(
        settings=test_settings.model_copy(update={"gemini_api_key": "test-key"}),
        client=_FakeGeminiClient(_SAMPLE_RECIPE_JSON),
    )
    recipe_svc = RecipeService(repository=repo)
    processor = VideoProcessingService(
        recipe_service=recipe_svc,
        storage_service=_StubStorageForPipeline(settings=test_settings, s3_client=FakeS3Client()),
        transcribe_service=_StubTranscribeService(),
        ai_provider=gemini,
        frame_extractor=lambda _p, _d: [],
        sleep_fn=lambda _: None,
    )
    client.app.dependency_overrides[get_video_processing_service] = lambda: processor

    headers = auth_headers_for("user-e2e")
    res = client.post(
        "/api/recipes",
        headers=headers,
        json={
            "recipe_name": "Jeera Aloo",
            "cook_name": "Nani",
            "language": "Hindi",
            "visibility": "private",
            "video_s3_key": "recordings/user-e2e/jeera.mp4",
        },
    )
    assert res.status_code == 201
    recipe_id = res.json()["recipe_id"]

    # Background task ran in TestClient -> status should now be 'review'
    status_res = client.get(f"/api/recipes/{recipe_id}/status", headers=headers)
    assert status_res.status_code == 200
    assert status_res.json()["status"] == "review"
    assert status_res.json()["progress"] == 100
