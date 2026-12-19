from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Optional
from uuid import UUID

from app.models.recipe import RecipeRecord, ReviewRecord


class RecipeRepository(ABC):
    """Abstract repository interface so storage backends (local, DynamoDB) are swappable."""

    @abstractmethod
    def create(self, recipe: RecipeRecord) -> RecipeRecord:
        """Persist a new recipe record."""

    @abstractmethod
    def get(self, recipe_id: UUID) -> Optional[RecipeRecord]:
        """Fetch a single recipe by UUID, or None if not found."""

    @abstractmethod
    def update(self, recipe: RecipeRecord) -> RecipeRecord:
        """Persist updates to an existing recipe record."""

    @abstractmethod
    def list(
        self,
        *,
        user_id: Optional[str] = None,
        language: Optional[str] = None,
        search: Optional[str] = None,
        status: Optional[str] = None,
        visibility: Optional[str] = None,
    ) -> list[RecipeRecord]:
        """List recipes matching optional filters, newest first."""

    @abstractmethod
    def list_public(
        self,
        *,
        language: Optional[str] = None,
        search: Optional[str] = None,
        limit: int = 20,
        offset: int = 0,
    ) -> tuple[list[RecipeRecord], int]:
        """List approved public recipes with pagination, returning (items, total_count)."""

    @abstractmethod
    def delete(self, recipe_id: UUID) -> bool:
        """Delete a recipe by UUID. Returns True if deleted, False if not found."""


class ReviewRepository(ABC):
    """Abstract repository interface for recipe reviews."""

    @abstractmethod
    def create(self, review: ReviewRecord) -> ReviewRecord:
        """Persist a new review, enforcing uniqueness on (recipe_id, user_id)."""

    @abstractmethod
    def get(self, review_id: UUID) -> Optional[ReviewRecord]:
        """Fetch a single review by ID."""

    @abstractmethod
    def get_by_recipe_and_user(self, recipe_id: UUID, user_id: str) -> Optional[ReviewRecord]:
        """Fetch a user's review for a specific recipe, if any."""

    @abstractmethod
    def list_by_recipe(self, recipe_id: UUID) -> list[ReviewRecord]:
        """List all reviews for a recipe, newest first."""

    @abstractmethod
    def update(self, review: ReviewRecord) -> ReviewRecord:
        """Persist updates to an existing review."""

    @abstractmethod
    def delete(self, review_id: UUID) -> bool:
        """Delete a review by ID."""

    @abstractmethod
    def delete_by_recipe(self, recipe_id: UUID) -> int:
        """Cascade-delete all reviews for a recipe."""
