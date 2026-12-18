from datetime import datetime, timezone
from typing import Any, Optional
from uuid import UUID

import boto3
from boto3.dynamodb.conditions import Attr, Key
from botocore.exceptions import BotoCoreError, ClientError

from app.core.exceptions import DatabaseServiceError
from app.core.logging import get_logger
from app.models.recipe import RecipeRecord, RecipeStatus
from app.repositories.base import RecipeRepository

logger = get_logger(__name__)


class DynamoDBRecipeRepository(RecipeRepository):
    """Amazon DynamoDB implementation of RecipeRepository."""

    def __init__(
        self,
        table_name: str,
        region_name: str,
        *,
        user_index_name: Optional[str] = "user_id-created_at-index",
        table: Optional[Any] = None,
    ) -> None:
        self._table_name = table_name
        self._user_index_name = user_index_name
        if table is not None:
            self._table = table
        else:
            resource = boto3.resource("dynamodb", region_name=region_name)
            self._table = resource.Table(table_name)

    def create(self, recipe: RecipeRecord) -> RecipeRecord:
        item = recipe.model_dump(mode="json")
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
            return RecipeRecord.model_validate(item) if item else None
        except (ClientError, BotoCoreError) as exc:
            logger.error(
                "DynamoDB get_item failed",
                extra={"recipe_id": str(recipe_id), "table": self._table_name},
            )
            raise DatabaseServiceError("Could not retrieve recipe from DynamoDB.") from exc

    def update(self, recipe: RecipeRecord) -> RecipeRecord:
        item = recipe.model_dump(mode="json")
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
    ) -> list[RecipeRecord]:
        filter_expr = None
        if language and language.lower() != "all":
            filter_expr = Attr("language").eq(language)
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

        records = [RecipeRecord.model_validate(item) for item in items]
        if search:
            q = search.strip().lower()
            records = [
                r
                for r in records
                if q in r.recipe_name.lower() or q in r.cook_name.lower()
            ]

        records.sort(key=lambda r: r.created_at, reverse=True)
        return records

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
