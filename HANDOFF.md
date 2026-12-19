# HANDOFF.md

## Completed work
- **Frontend (`Frontend/`)**: Built the React 19 + Vite + Tailwind CSS v4 consumer app with warm cream/burnt orange/deep brown/sage green editorial styling, responsive navigation, toast notifications, Axios client, clearly labeled Demo Mode data, and 5 routes (`/`, `/upload`, `/processing/:jobId`, `/recipes/:recipeId`, `/library`). Generated 4 editorial Indian food/kitchen images in `Frontend/public/images/`.
- **Backend (`Backend/`)**: Built the FastAPI backend with 9 endpoints (`GET /health`, `POST /api/recipes/upload-url`, `POST /api/recipes`, `GET /api/recipes/{recipe_id}/status`, `GET /api/recipes/{recipe_id}`, `PUT /api/recipes/{recipe_id}`, `POST /api/recipes/{recipe_id}/approve`, `GET /api/recipes`, `DELETE /api/recipes/{recipe_id}`).
- **Security & Validation**: Implemented HS256 JWT verification (`get_current_user`), per-recipe ownership checks on all read/status/list/update/approve/delete operations, controlled `review` -> `approved` workflow, `MAX_UPLOAD_SIZE_MB` + magic-byte content validation, and shared `validate_recipe_name` rules on create and update.
- **AWS Boto3 Services**: Implemented `StorageService` (S3 presigned upload/download, private AES256 artifact upload, existence checks), `TranscribeService` (`hi-IN`, `en-IN`, `IdentifyLanguage`), `BedrockService` (Converse API with text/image inputs, region + image-modality verification, JSON parsing), `DynamoDBRecipeRepository`, and `CloudWatchLogsHandler` with sensitive-field redaction.
- **Docs**: Created `docs/AWS_SETUP.md` and `Agent.md`.

## Key files
- **Frontend**: `Frontend/src/App.jsx`, `Frontend/src/services/api.js`, `Frontend/src/data/demoRecipes.js`, `Frontend/src/pages/{HomePage,UploadPage,ProcessingPage,RecipePage,LibraryPage}.jsx`, `Frontend/src/components/{Navbar,Footer,RecipeCard,StateMessage,ToastContext,useToast}.*`
- **Backend Core**: `Backend/app/main.py`, `Backend/app/core/{auth,config,exceptions,logging}.py`
- **Backend Models & Data**: `Backend/app/models/recipe.py`, `Backend/app/repositories/{base,local,dynamodb}.py`
- **Backend Services & API**: `Backend/app/services/{storage,transcribe,bedrock,recipe_service}.py`, `Backend/app/api/{dependencies,routes/health,routes/recipes}.py`
- **Tests & Docs**: `Backend/tests/*.py`, `Backend/tests/integration/test_aws_integration.py`, `docs/AWS_SETUP.md`, `Agent.md`

## Important decisions
- **Repository abstraction**: `RecipeRepository` decouples routes/services from persistence (`LocalRecipeRepository` for local dev/tests; `DynamoDBRecipeRepository` for AWS).
- **HS256 JWT auth**: `get_current_user` derives `user_id` strictly from verified Bearer JWT `sub` claims; client-supplied `user_id` is not accepted.
- **Status immutability on `PUT`**: `status` is excluded from `UpdateRecipeRequest`; only backend workflows and `POST /api/recipes/{recipe_id}/approve` (requiring `status == "review"`) change status.
- **Strict env-based AWS config**: `BEDROCK_MODEL_ID`, `AWS_REGION`, `S3_BUCKET_NAME`, `TRANSCRIBE_OUTPUT_BUCKET`, `DYNAMODB_TABLE_NAME`, `MAX_UPLOAD_SIZE_MB`, and `AUTH_JWT_SECRET` are read from environment variables; never hardcoded.

## Things that should not change
- Never trust client-supplied `user_id` or `status`.
- Never hardcode Bedrock model IDs or AWS credentials.
- Never log credentials, presigned URLs, raw transcripts, or binary media.
- Never simulate successful API responses or processing completion.
- Keep sample recipes strictly confined to clearly labeled Demo Mode.

## Verification results
- **Frontend**: `npm run lint` (`eslint .`) passed (0 errors, 0 warnings); `npm run build` (`vite build`) passed.
- **Backend**: `python -m pytest -v` in `Backend/` passed **33 passed, 4 skipped** (isolated unit/API/security tests passed with mocked AWS clients; the 4 real AWS integration tests in `Backend/tests/integration/test_aws_integration.py` were skipped because `RUN_AWS_INTEGRATION_TESTS=1` was not set).

## Unresolved issues
- **Bedrock prompt & async worker not wired**: `POST /api/recipes` creates the job in `uploaded` status, but the background pipeline invoking `TranscribeService`, video keyframe extraction, and `BedrockService.converse` with the culinary extraction prompt is not yet implemented.
- **Frontend ↔ Backend mismatch**: `Frontend/src/services/api.js` currently targets `/api/recipes/upload` and `/api/jobs/:jobId` without `Authorization: Bearer <token>`, `file_header_base64`, or the S3 presigned URL upload flow (`/api/recipes/upload-url` + S3 PUT + `POST /api/recipes`).
- **No auth token issuance endpoint**: Backend verifies HS256 JWTs, but no login/token endpoint or Cognito integration exists yet for browser clients.
- **Unverified against live AWS & live browser**: Real AWS integration tests have not been executed against an AWS account, and live browser QA could not run because Chrome remote debugging was unavailable.

## Next step
Implement the Bedrock culinary extraction prompt and background processing pipeline triggered by `POST /api/recipes` (linking `TranscribeService`, keyframe extraction, `BedrockService.converse`, and `RecipeService.advance_status`), then add a token issuance endpoint and align `Frontend/src/services/api.js` to use JWT auth and the presigned S3 upload + status polling endpoints.
