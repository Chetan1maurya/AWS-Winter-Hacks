from functools import lru_cache
from typing import Optional

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.auth import AuthenticatedUser
from app.core.config import Settings, get_settings
from app.core.exceptions import AuthenticationError
from app.core.firebase_auth import verify_firebase_id_token
from app.repositories.base import RecipeRepository, ReviewRepository
from app.repositories.dynamodb import DynamoDBRecipeRepository, DynamoDBReviewRepository
from app.repositories.local import LocalRecipeRepository, LocalReviewRepository
from app.services.bedrock import BedrockService
from app.services.recipe_service import RecipeService
from app.services.review_service import ReviewService
from app.services.storage import StorageService
from app.services.transcribe import TranscribeService
from app.services.whisper_transcribe import WhisperTranscribeService
_bearer_scheme = HTTPBearer(auto_error=False)


@lru_cache
def _build_repository(
    backend: str,
    local_path: str,
    table_name: str,
    region: str,
    user_index_name: str,
    visibility_index_name: str,
) -> RecipeRepository:
    if backend == "dynamodb":
        return DynamoDBRecipeRepository(
            table_name=table_name,
            region_name=region,
            user_index_name=user_index_name,
            visibility_index_name=visibility_index_name,
        )
    return LocalRecipeRepository(storage_path=local_path)


@lru_cache
def _build_review_repository(
    backend: str,
    local_reviews_path: str,
    reviews_table_name: str,
    region: str,
) -> ReviewRepository:
    if backend == "dynamodb":
        return DynamoDBReviewRepository(
            table_name=reviews_table_name,
            region_name=region,
        )
    return LocalReviewRepository(storage_path=local_reviews_path)


def get_recipe_repository(settings: Settings = Depends(get_settings)) -> RecipeRepository:
    return _build_repository(
        settings.repository_backend,
        settings.local_storage_path,
        settings.dynamodb_table_name,
        settings.aws_region,
        settings.dynamodb_user_index_name,
        settings.dynamodb_visibility_index_name,
    )


def get_review_repository(settings: Settings = Depends(get_settings)) -> ReviewRepository:
    return _build_review_repository(
        settings.repository_backend,
        settings.local_reviews_storage_path,
        settings.dynamodb_reviews_table_name,
        settings.aws_region,
    )


def get_recipe_service(
    repository: RecipeRepository = Depends(get_recipe_repository),
    review_repository: ReviewRepository = Depends(get_review_repository),
) -> RecipeService:
    return RecipeService(repository=repository, review_repository=review_repository)


def get_review_service(
    repository: RecipeRepository = Depends(get_recipe_repository),
    review_repository: ReviewRepository = Depends(get_review_repository),
) -> ReviewService:
    return ReviewService(recipe_repository=repository, review_repository=review_repository)


def get_storage_service(settings: Settings = Depends(get_settings)) -> StorageService:
    return StorageService(settings=settings)

def get_transcribe_service(settings: Settings = Depends(get_settings)) -> TranscribeService:
    if settings.transcribe_backend == "whisper":
        return WhisperTranscribeService(settings=settings)
    return TranscribeService(settings=settings)

def get_bedrock_service(settings: Settings = Depends(get_settings)) -> BedrockService:
    return BedrockService(settings=settings)


def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(_bearer_scheme),
    settings: Settings = Depends(get_settings),
) -> AuthenticatedUser:
    """Verify the Bearer Firebase Google ID token and return the authenticated user."""
    if credentials is None or credentials.scheme.lower() != "bearer" or not credentials.credentials:
        raise AuthenticationError("Missing or invalid Authorization Bearer token.")

    return verify_firebase_id_token(credentials.credentials, settings)
