from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response, status

from app.api.dependencies import get_current_user, get_recipe_service, get_storage_service
from app.core.auth import AuthenticatedUser
from app.models.recipe import (
    CreateRecipeRequest,
    RecipeListResponse,
    RecipeRecord,
    RecipeStatusResponse,
    UpdateRecipeRequest,
    UploadUrlRequest,
    UploadUrlResponse,
)
from app.services.recipe_service import RecipeService
from app.services.storage import StorageService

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
    current_user: AuthenticatedUser = Depends(get_current_user),
    recipe_service: RecipeService = Depends(get_recipe_service),
    storage_service: StorageService = Depends(get_storage_service),
) -> RecipeRecord:
    """Verify the uploaded object in S3 and create a recipe job owned by the authenticated user."""
    storage_service.verify_uploaded_object(payload.video_s3_key)
    return recipe_service.create_recipe_job(payload, user_id=current_user.user_id)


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
    "/{recipe_id}",
    response_model=RecipeRecord,
    status_code=status.HTTP_200_OK,
)
def get_recipe(
    recipe_id: UUID,
    current_user: AuthenticatedUser = Depends(get_current_user),
    recipe_service: RecipeService = Depends(get_recipe_service),
) -> RecipeRecord:
    """Fetch full structured recipe details for an owned recipe."""
    return recipe_service.get_recipe(recipe_id, user_id=current_user.user_id)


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


@router.get(
    "",
    response_model=RecipeListResponse,
    status_code=status.HTTP_200_OK,
)
def list_recipes(
    language: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    recipe_status: Optional[str] = Query(default=None, alias="status"),
    current_user: AuthenticatedUser = Depends(get_current_user),
    recipe_service: RecipeService = Depends(get_recipe_service),
) -> RecipeListResponse:
    """List recipes owned by the authenticated user with optional filters."""
    recipes = recipe_service.list_recipes(
        user_id=current_user.user_id,
        language=language,
        search=search,
        status=recipe_status,
    )
    return RecipeListResponse(recipes=recipes, total=len(recipes))


@router.delete(
    "/{recipe_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_recipe(
    recipe_id: UUID,
    current_user: AuthenticatedUser = Depends(get_current_user),
    recipe_service: RecipeService = Depends(get_recipe_service),
) -> Response:
    """Delete an owned recipe by UUID."""
    recipe_service.delete_recipe(recipe_id, user_id=current_user.user_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
