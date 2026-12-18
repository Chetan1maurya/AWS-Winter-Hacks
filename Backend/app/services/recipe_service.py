from datetime import datetime, timezone
from typing import Callable, Optional
from uuid import UUID, uuid4

from app.core.exceptions import (
    FileValidationError,
    InvalidStatusTransitionError,
    RecipeForbiddenError,
    RecipeNotFoundError,
)
from app.core.logging import get_logger
from app.models.recipe import (
    CreateRecipeRequest,
    RecipeRecord,
    RecipeStatus,
    RecipeStatusResponse,
    UpdateRecipeRequest,
)
from app.repositories.base import RecipeRepository

logger = get_logger(__name__)

STATUS_PROGRESS_MAP: dict[RecipeStatus, tuple[int, str]] = {
    RecipeStatus.UPLOADED: (15, "Recording uploaded and queued for processing."),
    RecipeStatus.TRANSCRIBING: (35, "Transcribing spoken instructions and kitchen notes."),
    RecipeStatus.ANALYZING: (60, "Analyzing visual cooking cues and timestamps."),
    RecipeStatus.GENERATING: (85, "Structuring ingredients, steps, and traditional tips."),
    RecipeStatus.REVIEW: (100, "Recipe is ready for your review."),
    RecipeStatus.APPROVED: (100, "Recipe approved and saved to your family library."),
    RecipeStatus.FAILED: (0, "Processing failed. Please inspect the error details."),
}

ALLOWED_TRANSITIONS: dict[RecipeStatus, set[RecipeStatus]] = {
    RecipeStatus.UPLOADED: {RecipeStatus.TRANSCRIBING, RecipeStatus.FAILED},
    RecipeStatus.TRANSCRIBING: {RecipeStatus.ANALYZING, RecipeStatus.FAILED},
    RecipeStatus.ANALYZING: {RecipeStatus.GENERATING, RecipeStatus.FAILED},
    RecipeStatus.GENERATING: {RecipeStatus.REVIEW, RecipeStatus.FAILED},
    RecipeStatus.REVIEW: {RecipeStatus.APPROVED, RecipeStatus.FAILED},
    RecipeStatus.APPROVED: {RecipeStatus.REVIEW},
    RecipeStatus.FAILED: {RecipeStatus.UPLOADED},
}


class RecipeService:
    """Orchestrates recipe lifecycle, ownership checks, status polling, and persistence."""

    def __init__(self, repository: RecipeRepository) -> None:
        self._repository = repository

    def _get_owned_recipe(self, recipe_id: UUID, user_id: str) -> RecipeRecord:
        record = self._repository.get(recipe_id)
        if not record:
            raise RecipeNotFoundError(str(recipe_id))
        if record.user_id != user_id:
            logger.warning(
                "Unauthorized recipe access attempt",
                extra={"recipe_id": str(recipe_id), "actor_user_id": user_id},
            )
            raise RecipeForbiddenError(str(recipe_id))
        return record

    def create_recipe_job(
        self,
        payload: CreateRecipeRequest,
        *,
        user_id: str,
    ) -> RecipeRecord:
        expected_prefix = f"recordings/{user_id}/"
        if not payload.video_s3_key.startswith(expected_prefix):
            raise FileValidationError(
                "video_s3_key must belong to the authenticated user's upload prefix."
            )

        now = datetime.now(timezone.utc)
        record = RecipeRecord(
            recipe_id=payload.recipe_id or uuid4(),
            user_id=user_id,
            recipe_name=payload.recipe_name,
            cook_name=payload.cook_name,
            language=payload.language,
            video_s3_key=payload.video_s3_key,
            transcript_s3_key=payload.transcript_s3_key,
            status=RecipeStatus.UPLOADED,
            created_at=now,
            updated_at=now,
        )
        created = self._repository.create(record)
        logger.info(
            "Created recipe processing job",
            extra={
                "recipe_id": str(created.recipe_id),
                "user_id": created.user_id,
                "status": created.status,
            },
        )
        return created

    def get_recipe(self, recipe_id: UUID, *, user_id: str) -> RecipeRecord:
        return self._get_owned_recipe(recipe_id, user_id)

    def get_recipe_status(self, recipe_id: UUID, *, user_id: str) -> RecipeStatusResponse:
        record = self._get_owned_recipe(recipe_id, user_id)
        status_enum = RecipeStatus(record.status)
        progress, message = STATUS_PROGRESS_MAP[status_enum]
        if status_enum == RecipeStatus.FAILED and record.error_message:
            message = record.error_message

        return RecipeStatusResponse(
            recipe_id=record.recipe_id,
            status=status_enum,
            progress=progress,
            message=message,
            error_message=record.error_message,
            updated_at=record.updated_at,
        )

    def advance_status(
        self,
        recipe_id: UUID,
        target_status: RecipeStatus,
        *,
        error_message: Optional[str] = None,
    ) -> RecipeRecord:
        """Backend-only workflow transition."""
        record = self._repository.get(recipe_id)
        if not record:
            raise RecipeNotFoundError(str(recipe_id))
        current = RecipeStatus(record.status)

        if target_status not in ALLOWED_TRANSITIONS.get(current, set()):
            raise InvalidStatusTransitionError(current.value, target_status.value)

        updated = record.model_copy(
            update={
                "status": target_status,
                "error_message": error_message if target_status == RecipeStatus.FAILED else None,
                "updated_at": datetime.now(timezone.utc),
            }
        )
        saved = self._repository.update(updated)
        logger.info(
            "Updated recipe job status",
            extra={
                "recipe_id": str(recipe_id),
                "from_status": current.value,
                "to_status": target_status.value,
            },
        )
        return saved

    def mark_failed(self, recipe_id: UUID, error_message: str) -> RecipeRecord:
        record = self._repository.get(recipe_id)
        if not record:
            raise RecipeNotFoundError(str(recipe_id))
        updated = record.model_copy(
            update={
                "status": RecipeStatus.FAILED,
                "error_message": error_message,
                "updated_at": datetime.now(timezone.utc),
            }
        )
        saved = self._repository.update(updated)
        logger.error(
            "Recipe processing job failed",
            extra={"recipe_id": str(recipe_id), "error_message": error_message},
        )
        return saved

    def run_processing_pipeline(
        self,
        recipe_id: UUID,
        stage_hooks: Optional[dict[RecipeStatus, Callable[[RecipeRecord], None]]] = None,
    ) -> RecipeRecord:
        """Execute sequential backend processing stages and update status at each step."""
        stages = (
            RecipeStatus.TRANSCRIBING,
            RecipeStatus.ANALYZING,
            RecipeStatus.GENERATING,
            RecipeStatus.REVIEW,
        )
        try:
            current = self._repository.get(recipe_id)
            if not current:
                raise RecipeNotFoundError(str(recipe_id))
            for stage in stages:
                current = self.advance_status(recipe_id, stage)
                if stage_hooks and stage in stage_hooks:
                    stage_hooks[stage](current)
            return current
        except Exception as exc:
            self.mark_failed(recipe_id, str(exc) or "Unexpected processing failure.")
            raise

    def update_recipe(
        self,
        recipe_id: UUID,
        payload: UpdateRecipeRequest,
        *,
        user_id: str,
    ) -> RecipeRecord:
        existing = self._get_owned_recipe(recipe_id, user_id)
        updates = {
            field_name: getattr(payload, field_name)
            for field_name in payload.model_fields_set
        }
        updates["updated_at"] = datetime.now(timezone.utc)
        updated_record = existing.model_copy(update=updates)
        saved = self._repository.update(updated_record)
        logger.info(
            "Updated recipe details",
            extra={"recipe_id": str(recipe_id), "user_id": user_id},
        )
        return saved

    def approve_recipe(self, recipe_id: UUID, *, user_id: str) -> RecipeRecord:
        """Approve a recipe only if owned by user_id and currently in 'review' status."""
        existing = self._get_owned_recipe(recipe_id, user_id)
        current = RecipeStatus(existing.status)
        if current != RecipeStatus.REVIEW:
            raise InvalidStatusTransitionError(current.value, RecipeStatus.APPROVED.value)

        updated = existing.model_copy(
            update={
                "status": RecipeStatus.APPROVED,
                "updated_at": datetime.now(timezone.utc),
            }
        )
        saved = self._repository.update(updated)
        logger.info(
            "Approved recipe",
            extra={"recipe_id": str(recipe_id), "user_id": user_id},
        )
        return saved

    def list_recipes(
        self,
        *,
        user_id: str,
        language: Optional[str] = None,
        search: Optional[str] = None,
        status: Optional[str] = None,
    ) -> list[RecipeRecord]:
        return self._repository.list(
            user_id=user_id,
            language=language,
            search=search,
            status=status,
        )

    def delete_recipe(self, recipe_id: UUID, *, user_id: str) -> None:
        self._get_owned_recipe(recipe_id, user_id)
        self._repository.delete(recipe_id)
        logger.info(
            "Deleted recipe",
            extra={"recipe_id": str(recipe_id), "user_id": user_id},
        )
