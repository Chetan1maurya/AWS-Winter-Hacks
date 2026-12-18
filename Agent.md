# Andaaz Se — Agent Collaboration & Project Guide

> **Purpose:** Single source of truth for all AI agents and engineers collaborating on **Andaaz Se** (AWS Winter Hackathon). Read this file before modifying code so work stays aligned across Frontend, Backend, AWS Infrastructure, and Prompt Engineering.

---

## 1. Hackathon Problem Statement, Objectives & Outcomes

### Problem Statement
Across Indian households, traditional family recipes are rarely written down with standardized measurements. Instead, elders cook ***andaaz se***—by intuition, visual cues (*"until the ghee separates along the edge of the handi"*), aroma, sound, and years of muscle memory. As younger generations move away or elders age, these irreplaceable culinary stories, regional techniques, and unspoken kitchen tips risk being lost forever.

### Objectives
1. **Capture Natural Kitchen Moments:** Allow families to upload candid cooking videos or voice recordings (`MP4`, `MOV`, `MP3`, `WAV`) in **Hindi**, **English**, or **Automatic (bilingual/Hinglish)** without forcing cooks to pause or measure everything upfront.
2. **Multimodal AI Understanding:** Combine speech transcription (**Amazon Transcribe**) with visual frame analysis and structured reasoning (**Amazon Bedrock Converse API**) to extract:
   - Structured ingredients & estimated quantities
   - Step-by-step instructions anchored to video timestamps
   - Visual cues (colour, texture, consistency changes)
   - Traditional heirloom tips & quotes
   - Missing-information warnings (flagging where quantities were added *andaaz se*)
3. **Human-in-the-Loop Preservation:** Let family members review, edit, and formally approve recipes before archiving them in a searchable, private family cookbook.
4. **Warm, Dignified Consumer Experience:** Present recipes in an editorial, heirloom-inspired interface (warm cream, burnt orange, deep brown, muted sage green)—never like a generic AI chatbot.

### Target Outcomes
- **End-to-End Working Pipeline:** Upload recording to private S3 via presigned URL -> asynchronous transcription & multimodal Bedrock extraction -> real-time status polling -> editable review & approval -> searchable DynamoDB-backed family library.
- **Security & Reliability:** JWT-verified user ownership on every recipe operation, magic-byte file validation, backend-controlled workflow status transitions, redacted structured logging to CloudWatch, and automated unit + integration test coverage.

---

## 2. Repository Structure

```text
AWS Winter Hack/
├── Agent.md                       # This collaboration & handoff guide
├── requirements.txt               # Python backend dependencies
├── docs/
│   └── AWS_SETUP.md               # AWS resources, IAM policy, env vars, integration test guide
├── prompts/
│   ├── backend.md                 # Backend specifications & security requirements
│   └── ui-design.md               # UI/UX design specifications
├── sample_data/                   # Placeholder for sample cooking videos/audio fixtures
├── Frontend/                      # React 19 + Vite + Tailwind CSS v4 consumer app
│   ├── .env / .env.example        # VITE_API_BASE_URL
│   ├── public/images/             # Editorial Indian food photography (hero + 3 dishes)
│   └── src/
│       ├── components/            # Navbar, Footer, RecipeCard, StateMessage, ToastContext, useToast
│       ├── data/demoRecipes.js    # Sample heirloom recipes (strictly for Home & Demo Mode)
│       ├── pages/                 # HomePage, UploadPage, ProcessingPage, RecipePage, LibraryPage
│       └── services/api.js        # Axios client (needs alignment with updated Backend endpoints)
└── Backend/                       # FastAPI + Pydantic v2 + Boto3 backend
    ├── .env.example               # Backend environment configuration template
    ├── pytest.ini                 # Registers `aws_integration` pytest marker
    ├── app/
    │   ├── main.py                # FastAPI app, CORS, X-Request-ID middleware, logging init
    │   ├── core/
    │   │   ├── auth.py            # HS256 JWT creation & constant-time verification
    │   │   ├── config.py          # pydantic-settings environment configuration
    │   │   ├── exceptions.py      # Domain exceptions & JSON error handlers
    │   │   └── logging.py         # Structured JSON logger, redaction, CloudWatchLogsHandler
    │   ├── models/
    │   │   └── recipe.py          # Pydantic schemas, RecipeStatus enum, validate_recipe_name
    │   ├── repositories/
    │   │   ├── base.py            # Abstract RecipeRepository interface
    │   │   ├── local.py           # Thread-safe local JSON repository for dev/tests
    │   │   └── dynamodb.py        # Amazon DynamoDB repository (GSI query + CRUD + update_status)
    │   ├── services/
    │   │   ├── storage.py         # S3 presigned upload/download, artifact upload, magic-byte checks
    │   │   ├── transcribe.py      # Amazon Transcribe async jobs (hi-IN, en-IN, auto) + S3 JSON fetch
    │   │   ├── bedrock.py         # Bedrock Converse API (text+image), model verification, JSON parser
    │   │   └── recipe_service.py  # Ownership checks, status lifecycle, approval, CRUD
    │   └── api/
    │       ├── dependencies.py    # DI for settings, repo, services, and `get_current_user`
    │       └── routes/
    │           ├── health.py      # GET /health
    │           └── recipes.py     # /api/recipes* endpoints
    └── tests/
        ├── conftest.py            # FakeS3Client, JWT helpers, isolated TestClient fixtures
        ├── test_health.py
        ├── test_upload_url.py
        ├── test_recipes.py
        ├── test_job_processing.py
        ├── test_auth_and_security.py
        ├── test_aws_services_unit.py
        └── integration/
            └── test_aws_integration.py  # Real AWS tests (gated by RUN_AWS_INTEGRATION_TESTS=1)
```

---

## 3. Work Completed (Verified)

### Frontend (`Frontend/`)
- **Design System & Pages:** Built complete responsive UI with editorial typography (`Cormorant Garamond` + `Plus Jakarta Sans`), warm cream (`#FAF5EC`), burnt orange (`#C85328`), deep brown (`#2C1B12`), and muted sage green (`#6B7F66`).
- **Routes Implemented:** `/` (`HomePage`), `/upload` (`UploadPage`), `/processing/:jobId` (`ProcessingPage`), `/recipes/:recipeId` (`RecipePage`), `/library` (`LibraryPage`).
- **Reusable UI:** `Navbar`, `Footer`, `RecipeCard`, `ToastProvider`/`useToast`, `LoadingCard`, `ErrorCard`.
- **Verification:** `npm run lint` (`eslint .`) and `npm run build` (`vite build`) passed with 0 errors.

### Backend (`Backend/`)
- **API Endpoints Implemented:**
  1. `GET /health`
  2. `POST /api/recipes/upload-url` (validates file format, size, extension/MIME match, and `file_header_base64` magic bytes; issues single PUT or multipart S3 presigned URLs)
  3. `POST /api/recipes` (verifies uploaded S3 object bytes + prefix ownership; returns UUID `recipe_id` immediately in `uploaded` status)
  4. `GET /api/recipes/{recipe_id}/status`
  5. `GET /api/recipes/{recipe_id}`
  6. `PUT /api/recipes/{recipe_id}` (content updates only; `status` cannot be set by client)
  7. `POST /api/recipes/{recipe_id}/approve` (verifies ownership + `status == "review"` -> `"approved"`)
  8. `GET /api/recipes` (scoped to authenticated user, supports `language`, `search`, `status` filters)
  9. `DELETE /api/recipes/{recipe_id}`
- **Security & Validation:**
  - HS256 JWT authentication via `get_current_user` (`Authorization: Bearer <token>`); client-supplied `user_id` is never accepted.
  - Ownership enforced on all read, status, update, approve, list, and delete endpoints (`403 Forbidden` on cross-user access).
  - Consistent `validate_recipe_name` (trim, reject blank/whitespace, max 120 chars) on create and update.
- **AWS Service Integrations:**
  - **S3 (`StorageService`):** Presigned upload/download URLs, encrypted private artifact uploads, object existence checks.
  - **Transcribe (`TranscribeService`):** Async jobs for `Hindi` (`hi-IN`), `English` (`en-IN`), and `Automatic` (`IdentifyLanguage=True`), job status polling, transcript JSON retrieval, transient retries.
  - **Bedrock (`BedrockService`):** Environment-driven `BEDROCK_MODEL_ID`, region + image-modality verification (`get_foundation_model`), multimodal `Converse` API, retry/backoff, safe JSON parsing.
  - **DynamoDB (`DynamoDBRecipeRepository`):** Full CRUD, atomic `update_status`, paginated GSI query on `user_id-created_at-index`.
  - **CloudWatch & Redaction (`logging.py`):** Structured JSON logs with `request_id` and `recipe_id`, automatic redaction of presigned URLs, credentials, and private transcripts.
- **Verification:** `python -m pytest -v` in `Backend/` passed **33 passed, 4 skipped** (the 4 skipped tests are real AWS integration tests gated by `RUN_AWS_INTEGRATION_TESTS=1`).

### Documentation
- Created [docs/AWS_SETUP.md](file:///c:/Users/Chetan%20Maurya/OneDrive/Desktop/AWS%20Winter%20Hack/docs/AWS_SETUP.md) with S3, DynamoDB, Bedrock, CloudWatch, and least-privilege IAM policy definitions.

---

## 4. What Is Left To Do (Prioritized Next Steps)

### Priority 0 — Core Product & Integration
1. **Bedrock Culinary Extraction Prompt & Pipeline (`Backend/`):**
   - Author the structured culinary extraction prompt (save prompt template in `prompts/` if desired) that turns Transcribe JSON + video keyframes into `ingredients`, `steps` (with timestamps), `visual_cues`, `traditional_tips`, and `missing_information`.
   - Implement keyframe extraction from cooking videos (note: `opencv-python-headless` is already installed in Python environment).
   - Wire a background job runner (FastAPI `BackgroundTasks` or AWS SQS/Lambda/Step Functions) triggered by `POST /api/recipes` that executes `TranscribeService` -> frame extraction -> `BedrockService.converse(...)` -> `RecipeService.advance_status(...)` through `uploaded` -> `transcribing` -> `analyzing` -> `generating` -> `review` (or `failed` with `error_message` on exception).
2. **Authentication Endpoint / Token Issuance (`Backend/` & `Frontend/`):**
   - Add a login/session endpoint (e.g., `POST /api/auth/token` or Amazon Cognito integration) so users in the browser can obtain a valid JWT for `Authorization: Bearer <token>`.
3. **Align Frontend API Client with Backend Contract (`Frontend/src/services/api.js` & Pages):**
   - Update `Frontend/src/services/api.js` to:
     - Attach `Authorization: Bearer <token>` on all API calls.
     - Read the first 32 bytes of the selected file (`File.slice(0, 32)` -> base64) and call `POST /api/recipes/upload-url`, upload the file directly to S3 via the returned presigned URL (supporting single PUT and multipart), and then call `POST /api/recipes`.
     - Poll `GET /api/recipes/{recipe_id}/status` (mapping backend statuses `uploaded`, `transcribing`, `analyzing`, `generating`, `review`, `approved`, `failed` to `ProcessingPage` stages).
     - Call `POST /api/recipes/{recipe_id}/approve` when the user clicks **Save Recipe** on `RecipePage`.

### Priority 1 — AWS Provisioning & End-to-End Verification
4. **Provision Real AWS Resources & Run Integration Tests:**
   - Create the private S3 buckets, DynamoDB table + GSI, CloudWatch log group, and enable Bedrock model access per [docs/AWS_SETUP.md](file:///c:/Users/Chetan%20Maurya/OneDrive/Desktop/AWS%20Winter%20Hack/docs/AWS_SETUP.md).
   - Configure `Backend/.env` and run `RUN_AWS_INTEGRATION_TESTS=1 python -m pytest -v -m aws_integration`.
5. **Sample Fixtures & Full Browser E2E QA:**
   - Add sample test media in `sample_data/` (or document test clips) and verify the complete upload -> process -> edit -> approve -> library flow in a real browser across desktop and mobile viewports.

---

## 5. Multi-Agent Collaboration Rules

- **Never hardcode secrets or model IDs:** All AWS settings (`AWS_REGION`, `S3_BUCKET_NAME`, `DYNAMODB_TABLE_NAME`, `BEDROCK_MODEL_ID`, `TRANSCRIBE_OUTPUT_BUCKET`, `MAX_UPLOAD_SIZE_MB`, `AUTH_JWT_SECRET`) must come from environment variables (`Backend/app/core/config.py`).
- **Never trust client-supplied `user_id` or `status`:** Always derive `user_id` from `get_current_user` and change `status` only through `RecipeService` workflows or `POST /api/recipes/{recipe_id}/approve`.
- **Never log sensitive data:** Do not log credentials, presigned URLs, raw transcripts, or binary media. Use `request_id_ctx` / `recipe_id_ctx` and `app.core.logging.get_logger`.
- **No fake success:** Never simulate successful API responses or processing stages; surface real errors cleanly.
- **Verify after every change:**
  - Backend: `cd Backend && python -m pytest -v`
  - Frontend: `cd Frontend && npm run lint && npm run build`
