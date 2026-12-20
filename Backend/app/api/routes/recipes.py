from typing import Optional
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, Query, Response, status

from app.api.dependencies import (
    get_current_user,
    get_recipe_service,
    get_review_service,
    get_storage_service,
    get_video_processing_service,
)
from app.core.auth import AuthenticatedUser
from app.core.config import Settings, get_settings
from app.models.recipe import (
    CreateRecipeRequest,
    CreateReviewRequest,
    RecipeDetailResponse,
    RecipeListResponse,
    RecipeRecord,
    RecipeStatusResponse,
    ReviewListResponse,
    ReviewRecord,
    UpdateRecipeRequest,
    UpdateReviewRequest,
    UpdateVisibilityRequest,
    UploadUrlRequest,
    UploadUrlResponse,
)
from app.services.recipe_service import RecipeService
from app.services.review_service import ReviewService
from app.services.storage import StorageService
from app.services.video_processing import VideoProcessingService

router = APIRouter(prefix="/api/recipes", tags=["Recipes"])


@router.post(
    "/upload-url",
    response_model=UploadUrlResponse,
    status_code=status.HTTP_200_OK,
)
def create_upload_url(
    payload: UploadUrlRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
    storage_service: StorageService = Depends(get_storage_service),
) -> UploadUrlResponse:
    """Validate recording metadata and content header, then issue a presigned S3 upload URL."""
    return storage_service.create_presigned_upload(payload, user_id=current_user.user_id)


@router.post(
    "",
    response_model=RecipeRecord,
    status_code=status.HTTP_201_CREATED,
)
def create_recipe(
    payload: CreateRecipeRequest,
    background_tasks: BackgroundTasks,
    current_user: AuthenticatedUser = Depends(get_current_user),
    recipe_service: RecipeService = Depends(get_recipe_service),
    storage_service: StorageService = Depends(get_storage_service),
    video_processor: VideoProcessingService = Depends(get_video_processing_service),
) -> RecipeRecord:
    """Verify the uploaded object in S3, create a recipe job, and queue background AI processing."""
    storage_service.verify_uploaded_object(payload.video_s3_key)
    created = recipe_service.create_recipe_job(payload, user_id=current_user.user_id)
    background_tasks.add_task(video_processor.process_recipe, created.recipe_id)
    return created


@router.get(
    "/public",
    response_model=RecipeListResponse,
    status_code=status.HTTP_200_OK,
)
def list_public_recipes(
    language: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    _current_user: AuthenticatedUser = Depends(get_current_user),
    recipe_service: RecipeService = Depends(get_recipe_service),
) -> RecipeListResponse:
    """Discover approved public recipes with search, language filter, and pagination."""
    items, total = recipe_service.list_public_recipes(
        language=language,
        search=search,
        limit=limit,
        offset=offset,
    )
    next_offset = offset + limit if (offset + limit) < total else None
    return RecipeListResponse(
        recipes=items,
        total=total,
        limit=limit,
        offset=offset,
        next_offset=next_offset,
    )


@router.get(
    "",
    response_model=RecipeListResponse,
    status_code=status.HTTP_200_OK,
)
def list_recipes(
    language: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    recipe_status: Optional[str] = Query(default=None, alias="status"),
    visibility: Optional[str] = Query(default=None),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    current_user: AuthenticatedUser = Depends(get_current_user),
    recipe_service: RecipeService = Depends(get_recipe_service),
) -> RecipeListResponse:
    """List recipes owned by the authenticated user (including private) with optional filters."""
    all_owned = recipe_service.list_recipes(
        user_id=current_user.user_id,
        language=language,
        search=search,
        status=recipe_status,
        visibility=visibility,
    )
    total = len(all_owned)
    paged = all_owned[offset : offset + limit]
    next_offset = offset + limit if (offset + limit) < total else None
    return RecipeListResponse(
        recipes=paged,
        total=total,
        limit=limit,
        offset=offset,
        next_offset=next_offset,
    )


@router.get(
    "/{recipe_id}/status",
    response_model=RecipeStatusResponse,
    status_code=status.HTTP_200_OK,
)
def get_recipe_status(
    recipe_id: UUID,
    current_user: AuthenticatedUser = Depends(get_current_user),
    recipe_service: RecipeService = Depends(get_recipe_service),
) -> RecipeStatusResponse:
    """Poll the current processing stage and any error message for an owned recipe."""
    return recipe_service.get_recipe_status(recipe_id, user_id=current_user.user_id)


@router.get(
    "/{recipe_id}/playback-url",
    status_code=status.HTTP_200_OK,
)
def get_recipe_playback_url(
    recipe_id: UUID,
    current_user: AuthenticatedUser = Depends(get_current_user),
    recipe_service: RecipeService = Depends(get_recipe_service),
    storage_service: StorageService = Depends(get_storage_service),
    settings: Settings = Depends(get_settings),
) -> dict:
    """Issue a short-lived presigned S3 GET URL only after checking recipe visibility & ownership."""
    url = recipe_service.get_playback_url(
        recipe_id,
        user_id=current_user.user_id,
        storage_service=storage_service,
    )
    return {
        "playback_url": url,
        "expires_in_seconds": settings.s3_playback_url_expiry_seconds,
    }


@router.get(
    "/{recipe_id}",
    response_model=RecipeDetailResponse,
    status_code=status.HTTP_200_OK,
)
def get_recipe(
    recipe_id: UUID,
    current_user: AuthenticatedUser = Depends(get_current_user),
    recipe_service: RecipeService = Depends(get_recipe_service),
    storage_service: StorageService = Depends(get_storage_service),
) -> RecipeDetailResponse:
    """Fetch full structured recipe details & authorized playback URL (404 for inaccessible private recipes)."""
    return recipe_service.get_recipe_detail(
        recipe_id,
        user_id=current_user.user_id,
        storage_service=storage_service,
    )


@router.put(
    "/{recipe_id}",
    response_model=RecipeRecord,
    status_code=status.HTTP_200_OK,
)
def update_recipe(
    recipe_id: UUID,
    payload: UpdateRecipeRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
    recipe_service: RecipeService = Depends(get_recipe_service),
) -> RecipeRecord:
    """Update structured recipe content fields for an owned recipe."""
    return recipe_service.update_recipe(recipe_id, payload, user_id=current_user.user_id)


@router.patch(
    "/{recipe_id}/visibility",
    response_model=RecipeRecord,
    status_code=status.HTTP_200_OK,
)
def update_recipe_visibility(
    recipe_id: UUID,
    payload: UpdateVisibilityRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
    recipe_service: RecipeService = Depends(get_recipe_service),
) -> RecipeRecord:
    """Allow only the recipe owner to switch visibility between 'public' and 'private'."""
    return recipe_service.change_visibility(
        recipe_id,
        payload.visibility,
        user_id=current_user.user_id,
    )


@router.post(
    "/{recipe_id}/approve",
    response_model=RecipeRecord,
    status_code=status.HTTP_200_OK,
)
def approve_recipe(
    recipe_id: UUID,
    current_user: AuthenticatedUser = Depends(get_current_user),
    recipe_service: RecipeService = Depends(get_recipe_service),
) -> RecipeRecord:
    """Approve an owned recipe that is currently in 'review' status."""
    return recipe_service.approve_recipe(recipe_id, user_id=current_user.user_id)


@router.delete(
    "/{recipe_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_recipe(
    recipe_id: UUID,
    current_user: AuthenticatedUser = Depends(get_current_user),
    recipe_service: RecipeService = Depends(get_recipe_service),
    storage_service: StorageService = Depends(get_storage_service),
) -> Response:
    """Delete an owned recipe, its associated reviews, and its S3 recording/transcript objects."""
    recipe_service.delete_recipe(
        recipe_id,
        user_id=current_user.user_id,
        storage_service=storage_service,
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ---------------------------------------------------------------------------
# Recipe Reviews Endpoints
# ---------------------------------------------------------------------------


@router.post(
    "/{recipe_id}/reviews",
    response_model=ReviewRecord,
    status_code=status.HTTP_201_CREATED,
)
def create_review(
    recipe_id: UUID,
    payload: CreateReviewRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
    review_service: ReviewService = Depends(get_review_service),
) -> ReviewRecord:
    """Submit a rating (1-5) and comment for an approved public recipe."""
    return review_service.create_review(recipe_id, payload, user_id=current_user.user_id)


@router.get(
    "/{recipe_id}/reviews",
    response_model=ReviewListResponse,
    status_code=status.HTTP_200_OK,
)
def list_reviews(
    recipe_id: UUID,
    current_user: AuthenticatedUser = Depends(get_current_user),
    review_service: ReviewService = Depends(get_review_service),
) -> ReviewListResponse:
    """List reviews and rating summary for an accessible recipe."""
    return review_service.list_reviews(recipe_id, viewer_user_id=current_user.user_id)


@router.put(
    "/{recipe_id}/reviews/{review_id}",
    response_model=ReviewRecord,
    status_code=status.HTTP_200_OK,
)
def update_review(
    recipe_id: UUID,
    review_id: UUID,
    payload: UpdateReviewRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
    review_service: ReviewService = Depends(get_review_service),
) -> ReviewRecord:
    """Update the authenticated user's own review."""
    return review_service.update_review(
        recipe_id,
        review_id,
        payload,
        user_id=current_user.user_id,
    )


@router.delete(
    "/{recipe_id}/reviews/{review_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_review(
    recipe_id: UUID,
    review_id: UUID,
    current_user: AuthenticatedUser = Depends(get_current_user),
    review_service: ReviewService = Depends(get_review_service),
) -> Response:
    """Delete the authenticated user's own review."""
    review_service.delete_review(recipe_id, review_id, user_id=current_user.user_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
