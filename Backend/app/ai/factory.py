from functools import lru_cache

from app.ai.base import AIProvider
from app.ai.providers.bedrock import BedrockProvider
from app.ai.providers.gemini import GeminiProvider
from app.core.config import Settings
from app.core.exceptions import AIConfigurationError
from app.core.logging import get_logger

logger = get_logger(__name__)


@lru_cache(maxsize=8)
def _cached_provider(
    provider_name: str,
    gemini_api_key: str,
    gemini_model: str,
    aws_region: str,
    bedrock_model_id: str,
) -> AIProvider:
    settings = Settings(
        ai_provider=provider_name,
        gemini_api_key=gemini_api_key,
        gemini_model=gemini_model,
        aws_region=aws_region,
        bedrock_model_id=bedrock_model_id,
    )
    if provider_name == "gemini":
        logger.info("Initializing AI provider", extra={"ai_provider": "gemini", "model": gemini_model})
        return GeminiProvider(settings=settings)
    if provider_name == "bedrock":
        logger.info("Initializing AI provider", extra={"ai_provider": "bedrock", "model": bedrock_model_id})
        return BedrockProvider(settings=settings)

    raise AIConfigurationError(
        f"Unsupported AI_PROVIDER '{provider_name}'. Supported providers: 'gemini', 'bedrock'."
    )


def create_ai_provider(settings: Settings) -> AIProvider:
    """
    Factory that returns the configured AIProvider ('gemini' or 'bedrock')
    without initializing unused providers or requiring their credentials.
    """
    provider_name = (settings.ai_provider or "").strip().lower()
    if provider_name not in {"gemini", "bedrock"}:
        raise AIConfigurationError(
            f"Unsupported AI_PROVIDER '{settings.ai_provider}'. Supported providers: 'gemini', 'bedrock'."
        )

    return _cached_provider(
        provider_name,
        settings.gemini_api_key.strip() if provider_name == "gemini" else "",
        settings.gemini_model.strip() if provider_name == "gemini" else "",
        settings.aws_region if provider_name == "bedrock" else "",
        settings.bedrock_model_id.strip() if provider_name == "bedrock" else "",
    )
