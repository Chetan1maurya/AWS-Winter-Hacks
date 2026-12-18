1). 
Act as a senior Python backend engineer.

Build the Andaaz Se backend using FastAPI.

The backend must support the following API endpoints:

1. GET /health
2. POST /api/recipes/upload-url
3. POST /api/recipes
4. GET /api/recipes/{recipe_id}/status
5. GET /api/recipes/{recipe_id}
6. PUT /api/recipes/{recipe_id}
7. GET /api/recipes
8. DELETE /api/recipes/{recipe_id}

REQUIREMENTS:

1. Use Pydantic models for request and response validation.
2. Use UUIDs for recipe identifiers.
3. Create a service layer separate from API routes.
4. Use environment-based configuration.
5. Add structured logging.
6. Add proper HTTP status codes.
7. Add exception handling.
8. Validate file formats and maximum file size.
9. Support multipart uploads only if needed.
10. Implement secure presigned S3 upload URLs.

RECIPE MODEL:

recipe_id
user_id
recipe_name
cook_name
language
video_s3_key
transcript_s3_key
ingredients
steps
traditional_tips
visual_cues
missing_information
status
created_at
updated_at

STATUS VALUES:

uploaded
transcribing
analyzing
generating
review
approved
failed

JOB PROCESSING:

- Return a recipe ID immediately after job creation.
- Allow frontend status polling.
- Update processing status at each stage.
- Store error information for failed jobs.
- Never report completion before successful processing.

Use a repository abstraction so DynamoDB can be
implemented without changing API route logic.

For local development, provide a lightweight local
repository implementation.

Write tests using pytest.

Do not implement the Bedrock prompt yet.
Focus on a reliable backend foundation.


2). 
Fix the following four backend issues in the existing Andaaz Se FastAPI project:

1. **User authentication:** Never trust `user_id` from the client. Derive it from a verified authentication token using a reusable FastAPI dependency. Enforce recipe ownership on every read, update and delete operation.

2. **Recipe status:** Remove `status` from `UpdateRecipeRequest`. Only backend-controlled workflows can change status. Implement a controlled approval mechanism that verifies ownership and recipe review status.

3. **File validation:** Add configurable `MAX_UPLOAD_SIZE_MB`, reject zero, negative and oversized files, allow only explicitly supported MIME types, and validate actual file content rather than trusting the client-provided content type.

4. **Recipe name validation:** Apply the same validation to creation and updates. Reject empty or whitespace-only names, trim whitespace and enforce a maximum length.

Add regression tests for all four changes. Preserve existing functionality, follow the current architecture, run the complete backend test suite, and report modified files, test results and remaining issues.

Do not use mock authentication or claim security fixes are complete without verification.