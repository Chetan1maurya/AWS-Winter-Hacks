from __future__ import annotations

import json
from pathlib import Path
from threading import RLock
from typing import Optional
from uuid import UUID

from app.core.exceptions import DuplicateReviewError
from app.models.recipe import RecipeRecord, RecipeStatus, RecipeVisibility, ReviewRecord
from app.repositories.base import RecipeRepository, ReviewRepository


class LocalRecipeRepository(RecipeRepository):
    """Thread-safe local JSON file repository for development and testing."""

    def __init__(self, storage_path: Optional[str] = None) -> None:
        self._lock = RLock()
        self._storage_path = Path(storage_path) if storage_path else None
        self._records: dict[str, RecipeRecord] = {}
        if self._storage_path:
            self._load_from_disk()

    def _load_from_disk(self) -> None:
        if not self._storage_path or not self._storage_path.exists():
            return
        raw = self._storage_path.read_text(encoding="utf-8").strip()
        if not raw:
            return
        items = json.loads(raw)
        for item in items:
            if "visibility" not in item:
                item["visibility"] = RecipeVisibility.PRIVATE.value
            record = RecipeRecord.model_validate(item)
            self._records[str(record.recipe_id)] = record

    def _flush_to_disk(self) -> None:
        if not self._storage_path:
            return
        self._storage_path.parent.mkdir(parents=True, exist_ok=True)
        serialized = [record.model_dump(mode="json") for record in self._records.values()]
        tmp_path = self._storage_path.with_suffix(".tmp")
        tmp_path.write_text(json.dumps(serialized, indent=2), encoding="utf-8")
        tmp_path.replace(self._storage_path)

    def create(self, recipe: RecipeRecord) -> RecipeRecord:
        with self._lock:
            self._records[str(recipe.recipe_id)] = recipe
            self._flush_to_disk()
            return recipe

    def get(self, recipe_id: UUID) -> Optional[RecipeRecord]:
        with self._lock:
            return self._records.get(str(recipe_id))

    def update(self, recipe: RecipeRecord) -> RecipeRecord:
        with self._lock:
            self._records[str(recipe.recipe_id)] = recipe
            self._flush_to_disk()
            return recipe

    def list(
        self,
        *,
        user_id: Optional[str] = None,
        language: Optional[str] = None,
        search: Optional[str] = None,
        status: Optional[str] = None,
        visibility: Optional[str] = None,
    ) -> list[RecipeRecord]:
        with self._lock:
            results = list(self._records.values())

        if user_id:
            results = [r for r in results if r.user_id == user_id]
        if visibility and visibility.lower() != "all":
            results = [r for r in results if str(r.visibility).lower() == visibility.lower()]
        if language and language.lower() != "all":
            results = [r for r in results if str(r.language).lower() == language.lower()]
        if status:
            results = [r for r in results if str(r.status).lower() == status.lower()]
        if search:
            q = search.strip().lower()
            results = [
                r
                for r in results
                if q in r.recipe_name.lower() or q in r.cook_name.lower()
            ]

        results.sort(key=lambda r: r.created_at, reverse=True)
        return results

    def list_public(
        self,
        *,
        language: Optional[str] = None,
        search: Optional[str] = None,
        limit: int = 20,
        offset: int = 0,
    ) -> tuple[list[RecipeRecord], int]:
        with self._lock:
            results = [
                r
                for r in self._records.values()
                if str(r.visibility) == RecipeVisibility.PUBLIC.value
                and str(r.status) == RecipeStatus.APPROVED.value
            ]

        if language and language.lower() != "all":
            results = [r for r in results if str(r.language).lower() == language.lower()]
        if search:
            q = search.strip().lower()
            results = [
                r
                for r in results
                if q in r.recipe_name.lower() or q in r.cook_name.lower()
            ]

        results.sort(key=lambda r: r.created_at, reverse=True)
        total = len(results)
        return results[offset : offset + limit], total

    def delete(self, recipe_id: UUID) -> bool:
        with self._lock:
            existed = str(recipe_id) in self._records
            if existed:
                del self._records[str(recipe_id)]
                self._flush_to_disk()
            return existed


class LocalReviewRepository(ReviewRepository):
    """Thread-safe local JSON repository for recipe reviews."""

    def __init__(self, storage_path: Optional[str] = None) -> None:
        self._lock = RLock()
        self._storage_path = Path(storage_path) if storage_path else None
        self._records: dict[str, ReviewRecord] = {}
        if self._storage_path:
            self._load_from_disk()

    def _load_from_disk(self) -> None:
        if not self._storage_path or not self._storage_path.exists():
            return
        raw = self._storage_path.read_text(encoding="utf-8").strip()
        if not raw:
            return
        items = json.loads(raw)
        for item in items:
            record = ReviewRecord.model_validate(item)
            self._records[str(record.id)] = record

    def _flush_to_disk(self) -> None:
        if not self._storage_path:
            return
        self._storage_path.parent.mkdir(parents=True, exist_ok=True)
        serialized = [record.model_dump(mode="json") for record in self._records.values()]
        tmp_path = self._storage_path.with_suffix(".tmp")
        tmp_path.write_text(json.dumps(serialized, indent=2), encoding="utf-8")
        tmp_path.replace(self._storage_path)

    def create(self, review: ReviewRecord) -> ReviewRecord:
        with self._lock:
            for existing in self._records.values():
                if existing.recipe_id == review.recipe_id and existing.user_id == review.user_id:
                    raise DuplicateReviewError(str(review.recipe_id))
            self._records[str(review.id)] = review
            self._flush_to_disk()
            return review

    def get(self, review_id: UUID) -> Optional[ReviewRecord]:
        with self._lock:
            return self._records.get(str(review_id))

    def get_by_recipe_and_user(self, recipe_id: UUID, user_id: str) -> Optional[ReviewRecord]:
        with self._lock:
            for existing in self._records.values():
                if existing.recipe_id == recipe_id and existing.user_id == user_id:
                    return existing
            return None

    def list_by_recipe(self, recipe_id: UUID) -> list[ReviewRecord]:
        with self._lock:
            items = [r for r in self._records.values() if r.recipe_id == recipe_id]
        items.sort(key=lambda r: r.created_at, reverse=True)
        return items

    def update(self, review: ReviewRecord) -> ReviewRecord:
        with self._lock:
            self._records[str(review.id)] = review
            self._flush_to_disk()
            return review

    def delete(self, review_id: UUID) -> bool:
        with self._lock:
            existed = str(review_id) in self._records
            if existed:
                del self._records[str(review_id)]
                self._flush_to_disk()
            return existed

    def delete_by_recipe(self, recipe_id: UUID) -> int:
        with self._lock:
            to_delete = [k for k, r in self._records.items() if r.recipe_id == recipe_id]
            for k in to_delete:
                del self._records[k]
            if to_delete:
                self._flush_to_disk()
            return len(to_delete)
