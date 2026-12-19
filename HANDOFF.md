# HANDOFF.md

## Completed work
- **Firebase Google-Only Authentication (Full-Stack)**:
  - **Backend**: Added `firebase-admin` token verification (`verify_firebase_id_token`) enforcing `sign_in_provider == "google.com"`, wired directly into `get_current_user`, and added `GET /api/auth/me`. Removed legacy HS256 `AUTH_JWT_SECRET`/`AUTH_JWT_ISSUER` config.
  - **Frontend**: Added Firebase Web SDK (`firebase.js`), `AuthProvider`/`useAuth`, `LoginPage.jsx` (`/login`, Google Sign-In only), `Navbar.jsx` Sign in with Google / Sign out UI, and automatic fresh ID token attachment in `api.js` Axios interceptor.
- **Recipe Visibility, Reviews & S3 Playback**: Implemented `public`/`private` visibility, `ReviewService`/`ReviewRepository`, short-lived presigned S3 playback URLs, idempotent migration (`migrate_visibility_and_reviews.py`), `ExplorePage.jsx`, and video timestamp jumping on `RecipePage.jsx`.
- **Layout & Mobile Polish**: Reduced horizontal outer spacing (`max-w-[1360px]`, `px-3 sm:px-5`), centered mobile headings/hero text, and removed `@vitejs/devtools` from `vite.config.js`.

## Key files
- **Backend Auth**: `Backend/app/core/{firebase_auth,auth,config}.py`, `Backend/app/api/{dependencies,routes/auth}.py`, `Backend/.env.example`, `Backend/tests/test_firebase_auth.py`
- **Frontend Auth**: `Frontend/src/services/{firebase,api}.js`, `Frontend/src/components/{AuthContext,useAuth,Navbar}.jsx`, `Frontend/src/pages/LoginPage.jsx`, `Frontend/src/App.jsx`, `Frontend/.env.example`
- **Core App**: `Backend/app/models/recipe.py`, `Backend/app/services/{recipe_service,review_service,storage,transcribe,bedrock}.py`, `Backend/app/repositories/{base,local,dynamodb}.py`, `Backend/app/api/routes/recipes.py`

## Important decisions
- **Google Sign-In only**: Both Frontend (`GoogleAuthProvider` only) and Backend (`verify_firebase_id_token` checking `firebase.sign_in_provider == "google.com"`) reject non-Google sign-in methods.
- **Ownership & 404 privacy**: `user_id` is derived strictly from the verified Firebase `uid`; inaccessible private/unapproved recipes return HTTP 404.

## Things that should not change
- Never trust client-supplied `user_id`, `status`, `average_rating`, or `review_count`.
- Never expose permanent public S3 URLs; issue short-lived presigned GET URLs only after authorization.
- Never hardcode Firebase credentials, AWS credentials, or Bedrock model IDs.

## Verification results
- **Backend**: `python -m pytest -v` in `Backend/` passed **42 passed, 4 skipped** (4 real AWS integration tests skipped unless `RUN_AWS_INTEGRATION_TESTS=1`).
- **Frontend**: `npm run lint` (`eslint .`) passed (0 errors, 0 warnings); `npm run build` (`vite build`) passed (`dist/assets/index-CRmcHop5.js`, `dist/assets/index-CB9gyze6.css`).

## Unresolved issues
- **Firebase credentials needed in `.env`**: User must populate `Frontend/.env` (`VITE_FIREBASE_*`) and `Backend/.env` (`FIREBASE_PROJECT_ID` + `FIREBASE_CREDENTIALS_PATH` or `FIREBASE_SERVICE_ACCOUNT_JSON`) from their Firebase Console project to sign in live.
- **Bedrock culinary prompt & async worker**: `POST /api/recipes` creates jobs in `uploaded` status; the background worker invoking `TranscribeService`, keyframe extraction, and `BedrockService.converse` is not yet wired.
- **Live AWS & Browser QA**: Real AWS integration tests and live browser E2E testing were not run in this environment.

## Next step
Populate Firebase credentials in `Frontend/.env` and `Backend/.env` (with Google Sign-In enabled in Firebase Console), then implement the background AI processing worker connecting `TranscribeService`, video keyframe extraction, and `BedrockService.converse`.
