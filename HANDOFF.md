# HANDOFF.md

## Completed work
- **Modular Provider-Agnostic AI Architecture (`Backend/app/ai/`)**:
  - Created `AIProvider` interface (`base.py`), `GeminiProvider` (`providers/gemini.py` using `google-genai`, default `gemini-3.5-flash-lite`), `BedrockProvider` (`providers/bedrock.py` wrapping `BedrockService`), and `create_ai_provider` factory (`factory.py`) switching via `AI_PROVIDER=gemini|bedrock`.
- **End-to-End Video Processing & Recipe Generation (`Backend/app/services/video_processing.py`)**:
  - Implemented `VideoProcessingService.process_recipe` orchestrating: `UPLOADED` -> `TRANSCRIBING` (`WhisperTranscribeService`) -> `ANALYZING` (S3 download + FFmpeg keyframe extraction) -> `GENERATING` (injected `AIProvider.generate_structured_recipe`) -> `REVIEW` (`RecipeService.save_generated_recipe`), or `FAILED` with `error_message` on error.
  - Wired `BackgroundTasks` into `POST /api/recipes` (`Backend/app/api/routes/recipes.py`) and `get_ai_provider()` / `get_video_processing_service()` into `Backend/app/api/dependencies.py`.
- **Local `faster-whisper`, Firebase Auth, Visibility, Reviews & S3 Playback**: All previously implemented features remain intact and verified.

## Key files
- **AI Abstraction & Providers**: `Backend/app/ai/{__init__,base,factory}.py`, `Backend/app/ai/providers/{__init__,gemini,bedrock}.py`
- **Processing & Services**: `Backend/app/services/{video_processing,recipe_service,storage,whisper_transcribe,transcribe,bedrock,review_service}.py`
- **Config, DI & Routes**: `Backend/app/core/{config,exceptions,logging}.py`, `Backend/app/models/recipe.py`, `Backend/app/api/{dependencies,routes/recipes}.py`, `Backend/.env.example`, `requirements.txt`
- **Tests**: `Backend/tests/test_ai_providers_and_pipeline.py`, `Backend/tests/conftest.py`

## Important decisions
- **Gemini as active default (`AI_PROVIDER=gemini`)**: Uses `GEMINI_API_KEY` and `GEMINI_MODEL=gemini-3.5-flash-lite` without requiring `BEDROCK_MODEL_ID`. Switching to `AI_PROVIDER=bedrock` requires zero route, service, repository, or frontend changes.
- **Factory isolation**: Only the selected provider is initialized and validated; unused provider credentials are never required.
- **API key redaction**: `api_key` and `gemini_api_key` are redacted in structured JSON logs.

## Things that should not change
- Never import `GeminiProvider` or `BedrockProvider` directly into routes or `RecipeService`; always inject `AIProvider` via `get_ai_provider()`.
- Never hardcode API keys or model IDs; read from environment variables.
- Never trust client-supplied `user_id`, `status`, `average_rating`, or `review_count`.

## Verification results
- **Backend**: `python -m compileall -q app` passed; `python -m pytest -v` passed **56 passed, 4 skipped** in 6.29s (4 real AWS integration tests skipped unless `RUN_AWS_INTEGRATION_TESTS=1`).
- **Startup Check**: `create_app()` verified `ai_provider: gemini`, `gemini_model: gemini-3.5-flash-lite`.

## Unresolved issues
- **User `Backend/.env` formatting & credentials**: User must set `AI_PROVIDER=gemini` and `GEMINI_API_KEY=<key>` in `Backend/.env` (and ensure any JSON value like `FIREBASE_SERVICE_ACCOUNT_JSON` is single-line or uses `FIREBASE_CREDENTIALS_PATH` so `python-dotenv` parses cleanly).
- **Live EC2 / Gemini / AWS E2E**: Automated tests used mocked Gemini, Bedrock, Whisper, S3, and FFmpeg; end-to-end execution with a real video file on EC2 with FFmpeg + `GEMINI_API_KEY` has not been run yet.

## Next step
Set `AI_PROVIDER=gemini` and `GEMINI_API_KEY` in `Backend/.env`, ensure FFmpeg is on PATH, and test uploading a real cooking video end-to-end against the running FastAPI + Vite servers.
