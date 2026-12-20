# HANDOFF.md

## Completed work
- **Local `faster-whisper` Transcription Integration**:
  - Updated `Backend/app/core/config.py` (`transcribe_backend: Literal["whisper", "aws"] = "whisper"`, `whisper_model_size="base"`, `whisper_device="cpu"`, `whisper_compute_type="int8"`), `Backend/.env.example`, and `requirements.txt` (`faster-whisper>=1.0.0`).
  - Hardened `Backend/app/services/whisper_transcribe.py` with thread-safe `_jobs_lock`, `BotoCoreError` handling, `ContentLength > 0` check on restart, and `ServerSideEncryption="AES256"` on uploaded transcript JSONs.
  - Kept `Backend/app/services/transcribe.py` (Amazon Transcribe) as fallback when `TRANSCRIBE_BACKEND=aws`; `get_transcribe_service()` returns `WhisperTranscribeService` by default.
  - Added EC2 Ubuntu deployment instructions to `docs/AWS_SETUP.md` and unit tests in `Backend/tests/test_whisper_transcribe.py`.
- **Firebase Google-Only Authentication, Visibility, Reviews & S3 Playback**: Implemented `firebase-admin` + Firebase Web SDK Google Sign-In, `GET /api/auth/me`, `ProtectedRoute`, `public`/`private` visibility, `ReviewService`, short-lived presigned S3 playback URLs, and `ExplorePage.jsx`.

## Key files
- **Transcription**: `Backend/app/services/{whisper_transcribe,transcribe}.py`, `Backend/app/api/dependencies.py`, `Backend/app/core/config.py`, `Backend/.env.example`, `requirements.txt`, `Backend/tests/test_whisper_transcribe.py`, `docs/AWS_SETUP.md`
- **Backend Core & Auth**: `Backend/app/main.py`, `Backend/app/core/{auth,firebase_auth,exceptions,logging}.py`, `Backend/app/api/routes/{auth,health,recipes}.py`
- **Backend Models & Data**: `Backend/app/models/recipe.py`, `Backend/app/repositories/{base,local,dynamodb}.py`, `Backend/app/services/{recipe_service,review_service,storage,bedrock}.py`
- **Frontend**: `Frontend/src/{App.jsx,services/api.js,services/firebase.js}`, `Frontend/src/components/{AuthContext,useAuth,ProtectedRoute,Navbar}.jsx`, `Frontend/src/pages/{HomePage,LoginPage,UploadPage,ProcessingPage,LibraryPage,ExplorePage,RecipePage}.jsx`

## Important decisions
- **Local `faster-whisper` default on EC2**: `TRANSCRIBE_BACKEND=whisper` is the default (`base` / `cpu` / `int8`) using a single-worker `ThreadPoolExecutor` and lazy thread-safe model singleton; `TranscribeService` remains intact as an AWS fallback.
- **Google Sign-In only**: Both Frontend and Backend (`verify_firebase_id_token`) enforce `sign_in_provider == "google.com"`.
- **Ownership & 404 privacy**: `user_id` is derived strictly from the verified Firebase `uid`; inaccessible private/unapproved recipes return HTTP 404.

## Things that should not change
- Never trust client-supplied `user_id`, `status`, `average_rating`, or `review_count`.
- Never expose permanent public S3 URLs; issue short-lived presigned GET URLs only after authorization.
- Never hardcode Firebase credentials, AWS keys, or Bedrock model IDs.

## Verification results
- **Backend**: `python -m pytest -v` in `Backend/` passed **47 passed, 4 skipped** (including `test_whisper_transcribe.py`; 4 real AWS integration tests skipped unless `RUN_AWS_INTEGRATION_TESTS=1`).
- **Frontend**: `npm run lint` (`eslint .`) passed (0 errors, 0 warnings); `npm run build` (`vite build`) passed.

## Unresolved issues
- **Bedrock culinary prompt & async worker**: `POST /api/recipes` creates jobs in `uploaded` status; the background worker invoking `get_transcribe_service()` (`WhisperTranscribeService`) -> keyframe extraction -> `BedrockService.converse` is not yet wired.
- **Live EC2 & AWS QA**: Real EC2 `faster-whisper` inference, real AWS integration tests (`RUN_AWS_INTEGRATION_TESTS=1`), and live browser E2E testing were not executed in this local Windows environment.

## Next step
Wire the background processing worker triggered by `POST /api/recipes` (calling `WhisperTranscribeService`, video keyframe extraction, and `BedrockService.converse`), then deploy and verify on the EC2 Ubuntu instance per `docs/AWS_SETUP.md`.
