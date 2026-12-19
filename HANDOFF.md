# HANDOFF.md

## Completed work
- **Recipe Visibility & Ownership (Full-Stack)**: Added `visibility` (`public` | `private`, defaulting to `private`) separate from processing `status`. Owners can view, edit, delete, approve, and toggle visibility of their own recipes; other authenticated users can discover/view/review only `public` + `approved` recipes and receive HTTP 404 for inaccessible private recipes.
- **Reviews & Ratings**: Added `ReviewRecord`, `ReviewRepository` (`LocalReviewRepository` + `DynamoDBReviewRepository` with uniqueness on `(recipe_id, user_id)`), `ReviewService` (preventing self-reviews, duplicate reviews, and cross-user/owner edits/deletes; sanitizing HTML comments; updating `average_rating` and `review_count`), and `/api/recipes/{recipe_id}/reviews` CRUD routes.
- **S3 Playback & Safe Deletion**: Added short-lived presigned GET `playback_url` generation gated by visibility/ownership checks (`GET /api/recipes/{recipe_id}` and `GET /api/recipes/{recipe_id}/playback-url`) and S3-first cleanup in `DELETE /api/recipes/{recipe_id}`.
- **Database Migration**: Created idempotent `Backend/app/migrations/migrate_visibility_and_reviews.py` to backfill `visibility='private'` and review aggregates on existing local/DynamoDB recipes without data loss.
- **Frontend Updates**: Aligned `Frontend/src/services/api.js` with JWT Bearer auth, presigned S3 upload + `POST /api/recipes`, status polling, visibility toggle, approval, and reviews; added `ExplorePage.jsx` (`/explore`), visibility selector on `UploadPage.jsx`, visibility/delete controls on `LibraryPage.jsx`, and video player with timestamp-jump + transcript + reviews on `RecipePage.jsx`.

## Key files
- **Backend Models & Migrations**: `Backend/app/models/recipe.py`, `Backend/app/migrations/migrate_visibility_and_reviews.py`, `Backend/app/core/{config,exceptions}.py`
- **Backend Repositories & Services**: `Backend/app/repositories/{base,local,dynamodb}.py`, `Backend/app/services/{recipe_service,review_service,storage}.py`
- **Backend API**: `Backend/app/api/{dependencies,routes/recipes}.py`
- **Backend Tests**: `Backend/tests/{conftest,test_auth_and_security,test_visibility_and_reviews}.py`
- **Frontend**: `Frontend/src/App.jsx`, `Frontend/src/services/api.js`, `Frontend/src/components/{Navbar,RecipeCard}.jsx`, `Frontend/src/pages/{UploadPage,ProcessingPage,LibraryPage,ExplorePage,RecipePage}.jsx`

## Important decisions
- **404 on inaccessible private recipes**: `GET /api/recipes/{id}`, `GET /api/recipes/{id}/playback-url`, and `GET /api/recipes/{id}/reviews` return HTTP 404 when a recipe is private/unapproved and the caller is not the owner, preventing UUID enumeration.
- **Public discovery requires `visibility == 'public'` AND `status == 'approved'`**: Unapproved or in-progress recipes never appear in `/api/recipes/public`.
- **Consistent S3 deletion**: `delete_recipe` deletes S3 objects before deleting reviews and recipe records so storage failures do not orphan S3 objects.

## Things that should not change
- Never trust client-supplied `user_id`, `status`, `average_rating`, or `review_count`.
- Never expose permanent public S3 URLs; keep buckets private and issue short-lived presigned GET URLs only after authorization.
- Never hardcode Bedrock model IDs or AWS credentials, and never log presigned URLs or private transcripts.

## Verification results
- **Backend**: `python -m pytest -v` in `Backend/` passed **38 passed, 4 skipped** (4 real AWS integration tests skipped unless `RUN_AWS_INTEGRATION_TESTS=1`).
- **Frontend**: `npm run lint` (`eslint .`) passed (0 errors, 0 warnings); `npm run build` (`vite build`) passed (`dist/assets/index-Bu0eU5t9.js`, `dist/assets/index-BcZx-WXC.css`).

## Unresolved issues
- **Bedrock culinary prompt & async worker**: `POST /api/recipes` creates jobs in `uploaded` status; the background worker invoking `TranscribeService` -> keyframe extraction -> `BedrockService.converse` is not yet wired.
- **Auth token issuance UI/endpoint**: Backend verifies HS256 JWTs and Frontend attaches `Authorization: Bearer <token>` from `localStorage`/`VITE_AUTH_TOKEN`, but a user-facing login/token issuance endpoint (or Cognito) is not yet implemented.
- **Live AWS & Browser QA**: Real AWS integration tests and live browser E2E testing were not run in this environment.

## Next step
Implement the background AI processing worker (wiring `TranscribeService`, video keyframe extraction, and `BedrockService.converse` prompt) and add an authentication login/token issuance flow so users can sign in directly from the Frontend.
