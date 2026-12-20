from __future__ import annotations

import json
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any, Optional
from uuid import UUID

import boto3
from boto3.dynamodb.conditions import Attr, Key
from botocore.exceptions import BotoCoreError, ClientError

from app.core.exceptions import DatabaseServiceError, DuplicateReviewError
from app.core.logging import get_logger
from app.models.recipe import RecipeRecord, RecipeStatus, RecipeVisibility, ReviewRecord
from app.repositories.base import RecipeRepository, ReviewRepository

logger = get_logger(__name__)


def _to_dynamodb_item(model: Any) -> dict[str, Any]:
    """Serialize a Pydantic model for DynamoDB, converting floats to Decimal."""
    return json.loads(model.model_dump_json(), parse_float=Decimal)


class DynamoDBRecipeRepository(RecipeRepository):
    """Amazon DynamoDB implementation of RecipeRepository."""

    def __init__(
        self,
        table_name: str,
        region_name: str,
        *,
        user_index_name: Optional[str] = "user_id-created_at-index",
        visibility_index_name: Optional[str] = "visibility-created_at-index",
        table: Optional[Any] = None,
    ) -> None:
        self._table_name = table_name
        self._user_index_name = user_index_name
        self._visibility_index_name = visibility_index_name
        if table is not None:
            self._table = table
        else:
            resource = boto3.resource("dynamodb", region_name=region_name)
            self._table = resource.Table(table_name)

    def create(self, recipe: RecipeRecord) -> RecipeRecord:
        item = _to_dynamodb_item(recipe)
        try:
            self._table.put_item(
                Item=item,
                ConditionExpression="attribute_not_exists(recipe_id)",
            )
            logger.info(
                "Persisted recipe to DynamoDB",
                extra={"recipe_id": str(recipe.recipe_id), "table": self._table_name},
            )
            return recipe
        except (ClientError, BotoCoreError) as exc:
            logger.error(
                "DynamoDB create failed",
                extra={"recipe_id": str(recipe.recipe_id), "table": self._table_name},
            )
            raise DatabaseServiceError("Could not create recipe in DynamoDB.") from exc

    def get(self, recipe_id: UUID) -> Optional[RecipeRecord]:
        try:
            response = self._table.get_item(Key={"recipe_id": str(recipe_id)})
            item = response.get("Item")
            if not item:
                return None
            if "visibility" not in item:
                item["visibility"] = RecipeVisibility.PRIVATE.value
            return RecipeRecord.model_validate(item)
        except (ClientError, BotoCoreError) as exc:
            logger.error(
                "DynamoDB get_item failed",
                extra={"recipe_id": str(recipe_id), "table": self._table_name},
            )
            raise DatabaseServiceError("Could not retrieve recipe from DynamoDB.") from exc

    def update(self, recipe: RecipeRecord) -> RecipeRecord:
        item = _to_dynamodb_item(recipe)
        try:
            self._table.put_item(Item=item)
            logger.info(
                "Updated recipe in DynamoDB",
                extra={"recipe_id": str(recipe.recipe_id), "table": self._table_name},
            )
            return recipe
        except (ClientError, BotoCoreError) as exc:
            logger.error(
                "DynamoDB update failed",
                extra={"recipe_id": str(recipe.recipe_id), "table": self._table_name},
            )
            raise DatabaseServiceError("Could not update recipe in DynamoDB.") from exc

    def update_status(
        self,
        recipe_id: UUID,
        status: RecipeStatus,
        *,
        error_message: Optional[str] = None,
    ) -> RecipeRecord:
        """Atomically update processing status and updated_at in DynamoDB."""
        now_iso = datetime.now(timezone.utc).isoformat()
        update_expr = "SET #st = :status, updated_at = :updated_at"
        expr_names = {"#st": "status"}
        expr_values: dict[str, Any] = {
            ":status": status.value,
            ":updated_at": now_iso,
        }
        if error_message is not None:
            update_expr += ", error_message = :err"
            expr_values[":err"] = error_message
        else:
            update_expr += " REMOVE error_message"

        try:
            response = self._table.update_item(
                Key={"recipe_id": str(recipe_id)},
                UpdateExpression=update_expr,
                ExpressionAttributeNames=expr_names,
                ExpressionAttributeValues=expr_values,
                ConditionExpression="attribute_exists(recipe_id)",
                ReturnValues="ALL_NEW",
            )
            return RecipeRecord.model_validate(response["Attributes"])
        except (ClientError, BotoCoreError) as exc:
            logger.error(
                "DynamoDB update_status failed",
                extra={"recipe_id": str(recipe_id), "status": status.value},
            )
            raise DatabaseServiceError("Could not update recipe status in DynamoDB.") from exc

    def list(
        self,
        *,
        user_id: Optional[str] = None,
        language: Optional[str] = None,
        search: Optional[str] = None,
        status: Optional[str] = None,
        visibility: Optional[str] = None,
    ) -> list[RecipeRecord]:
        filter_expr = None
        if visibility and visibility.lower() != "all":
            filter_expr = Attr("visibility").eq(visibility.lower())
        if language and language.lower() != "all":
            lang_expr = Attr("language").eq(language)
            filter_expr = lang_expr if filter_expr is None else filter_expr & lang_expr
        if status:
            status_expr = Attr("status").eq(status)
            filter_expr = status_expr if filter_expr is None else filter_expr & status_expr

        items: list[dict[str, Any]] = []
        try:
            if user_id and self._user_index_name:
                query_kwargs: dict[str, Any] = {
                    "IndexName": self._user_index_name,
                    "KeyConditionExpression": Key("user_id").eq(user_id),
                    "ScanIndexForward": False,
                }
                if filter_expr is not None:
                    query_kwargs["FilterExpression"] = filter_expr

                while True:
                    response = self._table.query(**query_kwargs)
                    items.extend(response.get("Items", []))
                    last_key = response.get("LastEvaluatedKey")
                    if not last_key:
                        break
                    query_kwargs["ExclusiveStartKey"] = last_key
            else:
                if user_id:
                    user_expr = Attr("user_id").eq(user_id)
                    filter_expr = user_expr if filter_expr is None else filter_expr & user_expr
                scan_kwargs: dict[str, Any] = {}
                if filter_expr is not None:
                    scan_kwargs["FilterExpression"] = filter_expr

                while True:
                    response = self._table.scan(**scan_kwargs)
                    items.extend(response.get("Items", []))
                    last_key = response.get("LastEvaluatedKey")
                    if not last_key:
                        break
                    scan_kwargs["ExclusiveStartKey"] = last_key
        except (ClientError, BotoCoreError) as exc:
            logger.error("DynamoDB list failed", extra={"table": self._table_name})
            raise DatabaseServiceError("Could not list recipes from DynamoDB.") from exc

        records = []
        for item in items:
            if "visibility" not in item:
                item["visibility"] = RecipeVisibility.PRIVATE.value
            records.append(RecipeRecord.model_validate(item))

        if search:
            q = search.strip().lower()
            records = [
                r
                for r in records
                if q in r.recipe_name.lower() or q in r.cook_name.lower()
            ]

        records.sort(key=lambda r: r.created_at, reverse=True)
        return records

    def list_public(
        self,
        *,
        language: Optional[str] = None,
        search: Optional[str] = None,
        limit: int = 20,
        offset: int = 0,
    ) -> tuple[list[RecipeRecord], int]:
        filter_expr = Attr("status").eq(RecipeStatus.APPROVED.value)
        if language and language.lower() != "all":
            filter_expr = filter_expr & Attr("language").eq(language)

        items: list[dict[str, Any]] = []
        try:
            if self._visibility_index_name:
                query_kwargs: dict[str, Any] = {
                    "IndexName": self._visibility_index_name,
                    "KeyConditionExpression": Key("visibility").eq(RecipeVisibility.PUBLIC.value),
                    "FilterExpression": filter_expr,
                    "ScanIndexForward": False,
                }
                while True:
                    response = self._table.query(**query_kwargs)
                    items.extend(response.get("Items", []))
                    last_key = response.get("LastEvaluatedKey")
                    if not last_key:
                        break
                    query_kwargs["ExclusiveStartKey"] = last_key
            else:
                scan_kwargs: dict[str, Any] = {
                    "FilterExpression": Attr("visibility").eq(RecipeVisibility.PUBLIC.value)
                    & filter_expr
                }
                while True:
                    response = self._table.scan(**scan_kwargs)
                    items.extend(response.get("Items", []))
                    last_key = response.get("LastEvaluatedKey")
                    if not last_key:
                        break
                    scan_kwargs["ExclusiveStartKey"] = last_key
        except (ClientError, BotoCoreError) as exc:
            logger.error("DynamoDB list_public failed", extra={"table": self._table_name})
            raise DatabaseServiceError("Could not list public recipes from DynamoDB.") from exc

        records = [RecipeRecord.model_validate(item) for item in items]
        if search:
            q = search.strip().lower()
            records = [
                r
                for r in records
                if q in r.recipe_name.lower() or q in r.cook_name.lower()
            ]
        records.sort(key=lambda r: r.created_at, reverse=True)
        total = len(records)
        return records[offset : offset + limit], total

    def delete(self, recipe_id: UUID) -> bool:
        try:
            response = self._table.delete_item(
                Key={"recipe_id": str(recipe_id)},
                ReturnValues="ALL_OLD",
            )
            deleted = "Attributes" in response
            if deleted:
                logger.info(
                    "Deleted recipe from DynamoDB",
                    extra={"recipe_id": str(recipe_id), "table": self._table_name},
                )
            return deleted
        except (ClientError, BotoCoreError) as exc:
            logger.error(
                "DynamoDB delete failed",
                extra={"recipe_id": str(recipe_id), "table": self._table_name},
            )
            raise DatabaseServiceError("Could not delete recipe from DynamoDB.") from exc


class DynamoDBReviewRepository(ReviewRepository):
    """Amazon DynamoDB repository for recipe reviews with uniqueness enforcement."""

    def __init__(
        self,
        table_name: str,
        region_name: str,
        *,
        table: Optional[Any] = None,
    ) -> None:
        self._table_name = table_name
        if table is not None:
            self._table = table
        else:
            resource = boto3.resource("dynamodb", region_name=region_name)
            self._table = resource.Table(table_name)

    @staticmethod
    def _unique_key(recipe_id: UUID, user_id: str) -> str:
        return f"UNIQUE#{recipe_id}#{user_id}"

    def create(self, review: ReviewRecord) -> ReviewRecord:
        item = _to_dynamodb_item(review)
        unique_id = self._unique_key(review.recipe_id, review.user_id)
        try:
            # Conditional uniqueness guard item + review item
            self._table.put_item(
                Item={"id": unique_id, "recipe_id": str(review.recipe_id), "user_id": review.user_id},
                ConditionExpression="attribute_not_exists(id)",
            )
            self._table.put_item(Item=item)
            return review
        except ClientError as exc:
            if exc.response.get("Error", {}).get("Code") == "ConditionalCheckFailedException":
                raise DuplicateReviewError(str(review.recipe_id)) from exc
            logger.error("DynamoDB review create failed", extra={"recipe_id": str(review.recipe_id)})
            raise DatabaseServiceError("Could not create review in DynamoDB.") from exc
        except BotoCoreError as exc:
            logger.error("DynamoDB review create error", extra={"recipe_id": str(review.recipe_id)})
            raise DatabaseServiceError("Could not create review in DynamoDB.") from exc

    def get(self, review_id: UUID) -> Optional[ReviewRecord]:
        try:
            resp = self._table.get_item(Key={"id": str(review_id)})
            item = resp.get("Item")
            if not item or str(item.get("id", "")).startswith("UNIQUE#"):
                return None
            return ReviewRecord.model_validate(item)
        except (ClientError, BotoCoreError) as exc:
            raise DatabaseServiceError("Could not fetch review from DynamoDB.") from exc

    def get_by_recipe_and_user(self, recipe_id: UUID, user_id: str) -> Optional[ReviewRecord]:
        reviews = self.list_by_recipe(recipe_id)
        for rev in reviews:
            if rev.user_id == user_id:
                return rev
        return None

    def list_by_recipe(self, recipe_id: UUID) -> list[ReviewRecord]:
        try:
            resp = self._table.scan(
                FilterExpression=Attr("recipe_id").eq(str(recipe_id))
                & Attr("rating").exists()
            )
            items = [ReviewRecord.model_validate(i) for i in resp.get("Items", [])]
            items.sort(key=lambda r: r.created_at, reverse=True)
            return items
        except (ClientError, BotoCoreError) as exc:
            raise DatabaseServiceError("Could not list reviews from DynamoDB.") from exc

    def update(self, review: ReviewRecord) -> ReviewRecord:
        try:
            self._table.put_item(Item=_to_dynamodb_item(review))
            return review
        except (ClientError, BotoCoreError) as exc:
            raise DatabaseServiceError("Could not update review in DynamoDB.") from exc

    def delete(self, review_id: UUID) -> bool:
        existing = self.get(review_id)
        if not existing:
            return False
        try:
            self._table.delete_item(Key={"id": str(review_id)})
            self._table.delete_item(
                Key={"id": self._unique_key(existing.recipe_id, existing.user_id)}
            )
            return True
        except (ClientError, BotoCoreError) as exc:
            raise DatabaseServiceError("Could not delete review from DynamoDB.") from exc

    def delete_by_recipe(self, recipe_id: UUID) -> int:
        reviews = self.list_by_recipe(recipe_id)
        count = 0
        for rev in reviews:
            if self.delete(rev.id):
                count += 1
        return count
