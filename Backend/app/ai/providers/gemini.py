from typing import Any, Optional

from app.ai.base import (
    AIProvider,
    AITextResponse,
    GeneratedRecipePayload,
    RECIPE_SYSTEM_PROMPT,
    VideoFrameInput,
    build_recipe_extraction_prompt,
    parse_recipe_json_payload,
)
from app.core.config import Settings
from app.core.exceptions import AIConfigurationError, AIProviderError
from app.core.logging import get_logger

logger = get_logger(__name__)

_MIME_MAP = {
    "jpg": "image/jpeg",
    "jpeg": "image/jpeg",
    "png": "image/png",
    "webp": "image/webp",
    "gif": "image/gif",
}


class GeminiProvider(AIProvider):
    """Google Gemini AIProvider implementation using the official `google-genai` SDK."""

    def __init__(
        self,
        settings: Settings,
        *,
        client: Optional[Any] = None,
    ) -> None:
        self._settings = settings
        self._api_key = settings.gemini_api_key.strip()
        self._model = settings.gemini_model.strip() or "gemini-3.5-flash-lite"
        self._client = client

        if self._client is None and not self._api_key:
            raise AIConfigurationError(
                "GEMINI_API_KEY environment variable is required when AI_PROVIDER=gemini."
            )

    @property
    def provider_name(self) -> str:
        return "gemini"

    def _get_client(self) -> Any:
        if self._client is None:
            from google import genai

            self._client = genai.Client(api_key=self._api_key)
        return self._client

    def _build_contents(
        self,
        prompt: str,
        images: Optional[list[VideoFrameInput]],
    ) -> list[Any]:
        from google.genai import types

        contents: list[Any] = [prompt]
        if images:
            for frame in images:
                mime_type = _MIME_MAP.get(frame.format.lower(), "image/jpeg")
                contents.append(types.Part.from_bytes(data=frame.data, mime_type=mime_type))
        return contents

    def _invoke(
        self,
        *,
        prompt: str,
        system_prompt: Optional[str],
        images: Optional[list[VideoFrameInput]],
        max_tokens: int,
        temperature: float,
        json_mode: bool = False,
    ) -> AITextResponse:
        from google.genai import types

        client = self._get_client()
        contents = self._build_contents(prompt, images)

        config_kwargs: dict[str, Any] = {
            "temperature": temperature,
            "max_output_tokens": max_tokens,
        }
        if system_prompt:
            config_kwargs["system_instruction"] = system_prompt
        if json_mode:
            config_kwargs["response_mime_type"] = "application/json"

        config = types.GenerateContentConfig(**config_kwargs)

        try:
            response = client.models.generate_content(
                model=self._model,
                contents=contents,
                config=config,
            )
        except TimeoutError as exc:
            logger.error("Gemini request timed out", extra={"model": self._model})
            raise AIProviderError("Gemini request timed out.") from exc
        except Exception as exc:
            logger.error(
                "Gemini API invocation failed",
                extra={"model": self._model, "error_type": type(exc).__name__},
            )
            raise AIProviderError(f"Gemini request failed: {type(exc).__name__}.") from exc

        text = (getattr(response, "text", None) or "").strip()
        if not text:
            raise AIProviderError("Gemini returned an empty response.")

        usage_meta = getattr(response, "usage_metadata", None)
        usage: dict[str, Any] = {}
        if usage_meta is not None:
            usage = {
                "prompt_tokens": getattr(usage_meta, "prompt_token_count", None),
                "output_tokens": getattr(usage_meta, "candidates_token_count", None),
                "total_tokens": getattr(usage_meta, "total_token_count", None),
            }

        return AITextResponse(
            text=text,
            provider=self.provider_name,
            model=self._model,
            usage=usage,
        )

    def generate_text(
        self,
        *,
        prompt: str,
        system_prompt: Optional[str] = None,
        images: Optional[list[VideoFrameInput]] = None,
        max_tokens: int = 2048,
        temperature: float = 0.2,
    ) -> AITextResponse:
        return self._invoke(
            prompt=prompt,
            system_prompt=system_prompt,
            images=images,
            max_tokens=max_tokens,
            temperature=temperature,
            json_mode=False,
        )

    def generate_structured_recipe(
        self,
        *,
        recipe_name: str,
        cook_name: str,
        language: str,
        transcript_text: str,
        frames: Optional[list[VideoFrameInput]] = None,
    ) -> GeneratedRecipePayload:
        prompt = build_recipe_extraction_prompt(
            recipe_name=recipe_name,
            cook_name=cook_name,
            language=language,
            transcript_text=transcript_text,
            frames=frames,
        )
        result = self._invoke(
            prompt=prompt,
            system_prompt=RECIPE_SYSTEM_PROMPT,
            images=frames,
            max_tokens=4096,
            temperature=0.1,
            json_mode=True,
        )
        return parse_recipe_json_payload(result.text)
