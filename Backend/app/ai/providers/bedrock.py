from typing import Optional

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
from app.core.exceptions import AIConfigurationError, AIProviderError, BedrockServiceError
from app.services.bedrock import BedrockService, ImageInput


class BedrockProvider(AIProvider):
    """AWS Bedrock AIProvider implementation delegating to BedrockService (Converse API)."""

    def __init__(
        self,
        settings: Settings,
        *,
        bedrock_service: Optional[BedrockService] = None,
    ) -> None:
        self._settings = settings
        if not settings.bedrock_model_id.strip():
            raise AIConfigurationError(
                "BEDROCK_MODEL_ID environment variable is required when AI_PROVIDER=bedrock."
            )
        self._service = bedrock_service or BedrockService(settings=settings)

    @property
    def provider_name(self) -> str:
        return "bedrock"

    @staticmethod
    def _to_bedrock_images(
        images: Optional[list[VideoFrameInput]],
    ) -> Optional[list[ImageInput]]:
        if not images:
            return None
        return [ImageInput(format=img.format, data=img.data) for img in images]

    def generate_text(
        self,
        *,
        prompt: str,
        system_prompt: Optional[str] = None,
        images: Optional[list[VideoFrameInput]] = None,
        max_tokens: int = 2048,
        temperature: float = 0.2,
    ) -> AITextResponse:
        try:
            result = self._service.converse(
                prompt=prompt,
                system_prompt=system_prompt,
                images=self._to_bedrock_images(images),
                max_tokens=max_tokens,
                temperature=temperature,
            )
        except BedrockServiceError:
            raise
        except Exception as exc:
            raise AIProviderError(f"Bedrock invocation failed: {exc}") from exc

        return AITextResponse(
            text=result.text,
            provider=self.provider_name,
            model=result.model_id,
            usage=result.usage,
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
        response = self.generate_text(
            prompt=prompt,
            system_prompt=RECIPE_SYSTEM_PROMPT,
            images=frames,
            max_tokens=4096,
            temperature=0.1,
        )
        return parse_recipe_json_payload(response.text)
