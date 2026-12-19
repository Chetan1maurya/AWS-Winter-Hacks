"""
Idempotent migration script to add recipe visibility (default: 'private'),
rating/review aggregates, and reviews storage for both Local JSON and DynamoDB backends.

Usage:
    cd Backend
    python -m app.migrations.migrate_visibility_and_reviews
"""

import json
from pathlib import Path
from typing import Any

import boto3

from app.core.config import Settings, get_settings
from app.core.logging import get_logger

logger = get_logger(__name__)


def migrate_local_storage(recipes_path: str, reviews_path: str) -> dict[str, int]:
    """Backfill visibility='private' and review fields on local JSON recipe records."""
    r_path = Path(recipes_path)
    migrated_count = 0
    total_count = 0

    if r_path.exists():
        raw = r_path.read_text(encoding="utf-8").strip()
        if raw:
            items: list[dict[str, Any]] = json.loads(raw)
            total_count = len(items)
            for item in items:
                changed = False
                if "visibility" not in item or item["visibility"] not in {"public", "private"}:
                    item["visibility"] = "private"
                    changed = True
                if "average_rating" not in item:
                    item["average_rating"] = 0.0
                    changed = True
                if "review_count" not in item:
                    item["review_count"] = 0
                    changed = True
                if "published_at" not in item:
                    item["published_at"] = None
                    changed = True
                if changed:
                    migrated_count += 1

            if migrated_count > 0:
                tmp = r_path.with_suffix(".tmp")
                tmp.write_text(json.dumps(items, indent=2), encoding="utf-8")
                tmp.replace(r_path)

    rev_path = Path(reviews_path)
    if not rev_path.exists():
        rev_path.parent.mkdir(parents=True, exist_ok=True)
        rev_path.write_text("[]", encoding="utf-8")

    return {"total_recipes": total_count, "migrated_recipes": migrated_count}


def migrate_dynamodb_recipes(settings: Settings) -> dict[str, int]:
    """Backfill visibility='private' and review aggregates on existing DynamoDB items."""
    resource = boto3.resource("dynamodb", region_name=settings.aws_region)
    table = resource.Table(settings.dynamodb_table_name)

    migrated = 0
    total = 0
    scan_kwargs: dict[str, Any] = {}
    while True:
        resp = table.scan(**scan_kwargs)
        for item in resp.get("Items", []):
            total += 1
            if "visibility" not in item:
                table.update_item(
                    Key={"recipe_id": item["recipe_id"]},
                    UpdateExpression=(
                        "SET visibility = if_not_exists(visibility, :priv), "
                        "average_rating = if_not_exists(average_rating, :zero_dec), "
                        "review_count = if_not_exists(review_count, :zero_int)"
                    ),
                    ExpressionAttributeValues={
                        ":priv": "private",
                        ":zero_dec": 0,
                        ":zero_int": 0,
                    },
                )
                migrated += 1
        last_key = resp.get("LastEvaluatedKey")
        if not last_key:
            break
        scan_kwargs["ExclusiveStartKey"] = last_key

    return {"total_recipes": total, "migrated_recipes": migrated}


def run_migration(settings: Settings | None = None) -> dict[str, int]:
    cfg = settings or get_settings()
    if cfg.repository_backend == "dynamodb":
        result = migrate_dynamodb_recipes(cfg)
    else:
        result = migrate_local_storage(cfg.local_storage_path, cfg.local_reviews_storage_path)
    logger.info("Completed visibility & reviews migration", extra=result)
    return result


if __name__ == "__main__":
    summary = run_migration()
    print(json.dumps(summary))
