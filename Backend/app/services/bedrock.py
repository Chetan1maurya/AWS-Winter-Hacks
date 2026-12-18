import json
import re
import time
from dataclasses import dataclass
from typing import Any, Callable, Optional

import boto3
from botocore.exceptions import BotoCoreError, ClientError

from app.core.config import Settings
from app.core.exceptions import BedrockServiceError
from app.core.logging import get_logger

logger = get_logger(__name__)

_TRANSIENT_BEDROCK_ERRORS = {
    "ThrottlingException",
    "ServiceUnavailableException",
    "ModelTimeoutException",
    "InternalServerException",
}

_SUPPORTED_IMAGE_FORMATS = {"jpeg", "png", "webp", "gif"}
_CODE_FENCE_RE = re.compile(r"^```(?:json)?\s*\n?(.*?)\n?```$", re.DOTALL | re.IGNORECASE)


@dataclass(frozen=True)
class ImageInput:
    """Binary image payload for Bedrock Converse API multimodal requests."""

    format: str  # jpeg | png | webp | gif
    data: bytes


@dataclass(frozen=True)
class BedrockConverseResult:
    """Structured result from Amazon Bedrock Converse API."""

    text: str
    stop_reason: Optional[str]
    usage: dict[str, Any]
    model_id: str


class BedrockService:
    """Amazon Bedrock Runtime wrapper using the Converse API with model verification."""

    def __init__(
        self,
        settings: Settings,
        runtime_client: Optional[Any] = None,
        control_client: Optional[Any] = None,
        max_retries: int = 3,
        sleep_fn: Callable[[float], None] = time.sleep,
    ) -> None:
        self._settings = settings
        self._runtime_client = runtime_client
        self._control_client = control_client
        self._max_retries = max_retries
        self._sleep = sleep_fn
        self._verified_model_id: Optional[str] = None

    def _get_runtime_client(self) -> Any:
        if self._runtime_client is None:
            self._runtime_client = boto3.client(
                "bedrock-runtime",
                region_name=self._settings.aws_region,
            )
        return self._runtime_client

    def _get_control_client(self) -> Any:
        if self._control_client is None:
            self._control_client = boto3.client(
                "bedrock",
                region_name=self._settings.aws_region,
            )
        return self._control_client

    def _require_model_id(self) -> str:
        model_id = self._settings.bedrock_model_id.strip()
        if not model_id:
            raise BedrockServiceError(
                "BEDROCK_MODEL_ID environment variable is not configured.",
                status_code=500,
            )
        return model_id

    def verify_model_availability(self) -> dict[str, Any]:
        """Verify the configured Bedrock model exists in region, is active, and supports images."""
        model_id = self._require_model_id()
        control = self._get_control_client()
        try:
            response = control.get_foundation_model(modelIdentifier=model_id)
            details = response.get("modelDetails", {})
            lifecycle_status = details.get("modelLifecycle", {}).get("status", "ACTIVE")
            if lifecycle_status not in {"ACTIVE", "LEGACY"}:
                raise BedrockServiceError(
                    f"Bedrock model '{model_id}' is not active in {self._settings.aws_region} (status: {lifecycle_status})."
                )

            input_modalities = details.get("inputModalities", [])
            if "IMAGE" not in input_modalities:
                raise BedrockServiceError(
                    f"Bedrock model '{model_id}' does not support image inputs (modalities: {input_modalities})."
                )

            self._verified_model_id = model_id
            logger.info(
                "Verified Bedrock model availability",
                extra={
                    "model_id": model_id,
                    "region": self._settings.aws_region,
                    "modalities": input_modalities,
                },
            )
            return details
        except BedrockServiceError:
            raise
        except ClientError as exc:
            code = exc.response.get("Error", {}).get("Code", "")
            logger.error(
                "Bedrock model verification failed",
                extra={"model_id": model_id, "region": self._settings.aws_region, "aws_error_code": code},
            )
            raise BedrockServiceError(
                f"Configured Bedrock model '{model_id}' is unavailable in region '{self._settings.aws_region}' ({code})."
            ) from exc
        except BotoCoreError as exc:
            logger.error("Bedrock control-plane connection error", extra={"model_id": model_id})
            raise BedrockServiceError("Could not reach Amazon Bedrock to verify model availability.") from exc

    def converse(
        self,
        *,
        prompt: str,
        system_prompt: Optional[str] = None,
        images: Optional[list[ImageInput]] = None,
        max_tokens: int = 2048,
        temperature: float = 0.2,
        verify_model: bool = True,
    ) -> BedrockConverseResult:
        """Invoke Amazon Bedrock Converse API with text and optional image inputs."""
        model_id = self._require_model_id()
        if verify_model and self._verified_model_id != model_id:
            self.verify_model_availability()

        content_blocks: list[dict[str, Any]] = [{"text": prompt}]
        if images:
            for img in images:
                fmt = img.format.lower()
                if fmt == "jpg":
                    fmt = "jpeg"
                if fmt not in _SUPPORTED_IMAGE_FORMATS:
                    raise BedrockServiceError(
                        f"Unsupported image format '{img.format}' for Bedrock Converse.",
                        status_code=422,
                    )
                content_blocks.append(
                    {
                        "image": {
                            "format": fmt,
                            "source": {"bytes": img.data},
                        }
                    }
                )

        kwargs: dict[str, Any] = {
            "modelId": model_id,
            "messages": [{"role": "user", "content": content_blocks}],
            "inferenceConfig": {
                "maxTokens": max_tokens,
                "temperature": temperature,
            },
        }
        if system_prompt:
            kwargs["system"] = [{"text": system_prompt}]

        runtime = self._get_runtime_client()
        attempt = 0
        while True:
            try:
                response = runtime.converse(**kwargs)
                output_message = response.get("output", {}).get("message", {})
                parts = output_message.get("content", [])
                text_chunks = [part["text"] for part in parts if "text" in part]
                combined_text = "\n".join(text_chunks).strip()
                if not combined_text:
                    raise BedrockServiceError("Bedrock returned an empty response.")

                return BedrockConverseResult(
                    text=combined_text,
                    stop_reason=response.get("stopReason"),
                    usage=response.get("usage", {}),
                    model_id=model_id,
                )
            except BedrockServiceError:
                raise
            except ClientError as exc:
                code = exc.response.get("Error", {}).get("Code", "")
                if code in _TRANSIENT_BEDROCK_ERRORS and attempt < self._max_retries:
                    attempt += 1
                    delay = 0.5 * (2 ** (attempt - 1))
                    logger.warning(
                        "Transient Amazon Bedrock error; retrying",
                        extra={"model_id": model_id, "aws_error_code": code, "attempt": attempt},
                    )
                    self._sleep(delay)
                    continue
                logger.error(
                    "Amazon Bedrock Converse error",
                    extra={"model_id": model_id, "aws_error_code": code},
                )
                raise BedrockServiceError(f"Amazon Bedrock request failed ({code}).") from exc
            except BotoCoreError as exc:
                if attempt < self._max_retries:
                    attempt += 1
                    self._sleep(0.5 * (2 ** (attempt - 1)))
                    continue
                logger.error("Amazon Bedrock connection error", extra={"model_id": model_id})
                raise BedrockServiceError("Amazon Bedrock request failed due to a connection error.") from exc

    @staticmethod
    def parse_json_response(raw_text: str) -> dict[str, Any] | list[Any]:
        """Safely parse JSON from a Bedrock text response, stripping optional markdown fences."""
        cleaned = raw_text.strip()
        fence_match = _CODE_FENCE_RE.match(cleaned)
        if fence_match:
            cleaned = fence_match.group(1).strip()

        try:
            parsed = json.loads(cleaned)
        except json.JSONDecodeError as exc:
            logger.error("Failed to parse JSON from Bedrock response")
            raise BedrockServiceError("Model response was not valid JSON.") from exc

        if not isinstance(parsed, (dict, list)):
            raise BedrockServiceError("Model JSON response must be an object or array.")
        return parsed
