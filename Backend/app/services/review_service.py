from datetime import datetime, timezone
from uuid import UUID

from app.core.exceptions import (
    RecipeForbiddenError,
    RecipeNotFoundError,
    ReviewForbiddenError,
    ReviewNotFoundError,
)
from app.core.logging import get_logger
from app.models.recipe import (
    CreateReviewRequest,
    RecipeStatus,
    RecipeVisibility,
    ReviewListResponse,
    ReviewRecord,
    UpdateReviewRequest,
)
from app.repositories.base import RecipeRepository, ReviewRepository

logger = get_logger(__name__)


class ReviewService:
    """Manages ratings and written reviews on public, approved recipes."""

    def __init__(
        self,
        recipe_repository: RecipeRepository,
        review_repository: ReviewRepository,
    ) -> None:
        self._recipe_repo = recipe_repository
        self._review_repo = review_repository

    def _require_accessible_recipe(self, recipe_id: UUID, viewer_user_id: str):
        recipe = self._recipe_repo.get(recipe_id)
        if not recipe:
            raise RecipeNotFoundError(str(recipe_id))
        if recipe.user_id == viewer_user_id:
            return recipe
        if (
            str(recipe.visibility) == RecipeVisibility.PUBLIC.value
            and str(recipe.status) == RecipeStatus.APPROVED.value
        ):
            return recipe
        raise RecipeNotFoundError(str(recipe_id))

    def _recalculate_aggregates(self, recipe_id: UUID) -> tuple[float, int]:
        reviews = self._review_repo.list_by_recipe(recipe_id)
        count = len(reviews)
        avg = round(sum(r.rating for r in reviews) / count, 2) if count > 0 else 0.0
        recipe = self._recipe_repo.get(recipe_id)
        if recipe is not None:
            self._recipe_repo.update(
                recipe.model_copy(
                    update={
                        "average_rating": avg,
                        "review_count": count,
                        "updated_at": datetime.now(timezone.utc),
                    }
                )
            )
        return avg, count

    def create_review(
        self,
        recipe_id: UUID,
        payload: CreateReviewRequest,
        *,
        user_id: str,
    ) -> ReviewRecord:
        recipe = self._require_accessible_recipe(recipe_id, user_id)

        if recipe.user_id == user_id:
            raise ReviewForbiddenError("You cannot review your own recipe.")

        if (
            str(recipe.visibility) != RecipeVisibility.PUBLIC.value
            or str(recipe.status) != RecipeStatus.APPROVED.value
        ):
            raise RecipeNotFoundError(str(recipe_id))

        now = datetime.now(timezone.utc)
        review = ReviewRecord(
            recipe_id=recipe_id,
            user_id=user_id,
            rating=payload.rating,
            comment=payload.comment,
            created_at=now,
            updated_at=now,
        )
        created = self._review_repo.create(review)
        self._recalculate_aggregates(recipe_id)
        logger.info(
            "Created recipe review",
            extra={"recipe_id": str(recipe_id), "review_id": str(created.id), "user_id": user_id},
        )
        return created

    def list_reviews(self, recipe_id: UUID, *, viewer_user_id: str) -> ReviewListResponse:
        recipe = self._require_accessible_recipe(recipe_id, viewer_user_id)
        reviews = self._review_repo.list_by_recipe(recipe_id)
        count = len(reviews)
        avg = round(sum(r.rating for r in reviews) / count, 2) if count > 0 else 0.0
        return ReviewListResponse(
            reviews=reviews,
            total=count,
            average_rating=avg if count > 0 else recipe.average_rating,
            review_count=count,
        )

    def update_review(
        self,
        recipe_id: UUID,
        review_id: UUID,
        payload: UpdateReviewRequest,
        *,
        user_id: str,
    ) -> ReviewRecord:
        self._require_accessible_recipe(recipe_id, user_id)
        existing = self._review_repo.get(review_id)
        if not existing or existing.recipe_id != recipe_id:
            raise ReviewNotFoundError(str(review_id))
        if existing.user_id != user_id:
            raise ReviewForbiddenError("You can only edit your own review.")

        updates = {
            field_name: getattr(payload, field_name)
            for field_name in payload.model_fields_set
        }
        updates["updated_at"] = datetime.now(timezone.utc)
        updated = self._review_repo.update(existing.model_copy(update=updates))
        self._recalculate_aggregates(recipe_id)
        logger.info(
            "Updated recipe review",
            extra={"recipe_id": str(recipe_id), "review_id": str(review_id), "user_id": user_id},
        )
        return updated

    def delete_review(
        self,
        recipe_id: UUID,
        review_id: UUID,
        *,
        user_id: str,
    ) -> None:
        self._require_accessible_recipe(recipe_id, user_id)
        existing = self._review_repo.get(review_id)
        if not existing or existing.recipe_id != recipe_id:
            raise ReviewNotFoundError(str(review_id))
        if existing.user_id != user_id:
            raise ReviewForbiddenError("You can only delete your own review.")

        self._review_repo.delete(review_id)
        self._recalculate_aggregates(recipe_id)
        logger.info(
            "Deleted recipe review",
            extra={"recipe_id": str(recipe_id), "review_id": str(review_id), "user_id": user_id},
        )
