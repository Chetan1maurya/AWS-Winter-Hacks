from abc import ABC, abstractmethod
from typing import Optional
from uuid import UUID

from app.models.recipe import RecipeRecord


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
    ) -> list[RecipeRecord]:
        """List recipes matching optional filters, newest first."""

    @abstractmethod
    def delete(self, recipe_id: UUID) -> bool:
        """Delete a recipe by UUID. Returns True if deleted, False if not found."""
