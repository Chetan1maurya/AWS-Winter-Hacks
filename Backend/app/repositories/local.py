import json
from pathlib import Path
from threading import RLock
from typing import Optional
from uuid import UUID

from app.models.recipe import RecipeRecord
from app.repositories.base import RecipeRepository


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
    ) -> list[RecipeRecord]:
        with self._lock:
            results = list(self._records.values())

        if user_id:
            results = [r for r in results if r.user_id == user_id]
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

    def delete(self, recipe_id: UUID) -> bool:
        with self._lock:
            existed = str(recipe_id) in self._records
            if existed:
                del self._records[str(recipe_id)]
                self._flush_to_disk()
            return existed
