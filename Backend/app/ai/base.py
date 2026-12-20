import json
import re
from abc import ABC, abstractmethod
from typing import Any, Optional

from pydantic import BaseModel, Field, ValidationError

from app.core.exceptions import AIProviderError
from app.models.recipe import IngredientItem, RecipeStep, VisualCueItem

_CODE_FENCE_RE = re.compile(r"^```(?:json)?\s*\n?(.*?)\n?```$", re.DOTALL | re.IGNORECASE)

RECIPE_SYSTEM_PROMPT = (
    "You are a culinary archivist for Andaaz Se, preserving traditional home-cooked family recipes. "
    "Analyze the spoken narration transcript and video keyframes carefully. "
    "Never invent ingredients, quantities, or cooking steps that are not supported by the transcript or frames. "
    "Whenever a quantity or timing is added 'andaaz se' (by intuition) or is unclear, explicitly record it in "
    "missing_information instead of guessing exact measurements. "
    "Return strictly valid JSON matching the requested schema."
)


class VideoFrameInput(BaseModel):
    """A single video keyframe extracted for multimodal AI analysis."""

    timestamp: str = Field(default="00:00", max_length=32)
    format: str = Field(default="jpeg", max_length=16)
    data: bytes


class AITextResponse(BaseModel):
    """Normalized text generation response across all AI providers."""

    text: str
    provider: str
    model: str
    usage: dict[str, Any] = Field(default_factory=dict)


class GeneratedRecipePayload(BaseModel):
    """Normalized structured recipe output produced by any AIProvider."""

    recipe_name: Optional[str] = None
    description: str = ""
    prep_time: str = ""
    cook_time: str = ""
    ingredients: list[IngredientItem] = Field(default_factory=list)
    steps: list[RecipeStep] = Field(default_factory=list)
    visual_cues: list[VisualCueItem] = Field(default_factory=list)
    traditional_tips: list[str] = Field(default_factory=list)
    missing_information: list[str] = Field(default_factory=list)


def build_recipe_extraction_prompt(
    *,
    recipe_name: str,
    cook_name: str,
    language: str,
    transcript_text: str,
    frames: Optional[list[VideoFrameInput]] = None,
) -> str:
    """Build a consistent multimodal recipe-extraction prompt for all providers."""
    frame_notes = (
        ", ".join(f"frame_{i + 1} at {f.timestamp}" for i, f in enumerate(frames))
        if frames
        else "No video frames available (audio-only or frame extraction unavailable)."
    )

    return (
        f"Recipe Title: {recipe_name}\n"
        f"Cook Name: {cook_name}\n"
        f"Spoken Language: {language}\n"
        f"Video Keyframes Provided: {frame_notes}\n\n"
        "Narration Transcript:\n"
        f"{transcript_text.strip() or '(No spoken transcript available)'}\n\n"
        "Extract a structured JSON object with these exact keys:\n"
        "{\n"
        '  "recipe_name": string,\n'
        '  "description": string (1-2 sentence warm summary based only on evidence),\n'
        '  "prep_time": string (e.g., "15 mins" or "" if unknown),\n'
        '  "cook_time": string (e.g., "30 mins" or "" if unknown),\n'
        '  "ingredients": [{"name": string, "quantity": string, "notes": string}],\n'
        '  "steps": [{"step_number": integer, "title": string, "description": string, "timestamp": string, "visual_cue": string}],\n'
        '  "visual_cues": [{"timestamp": string, "cue": string}],\n'
        '  "traditional_tips": [string],\n'
        '  "missing_information": [string]\n'
        "}\n"
        "Respond with JSON only."
    )


def parse_recipe_json_payload(raw_text: str) -> GeneratedRecipePayload:
    """Safely parse and Pydantic-validate JSON output from any AI provider."""
    if not raw_text or not raw_text.strip():
        raise AIProviderError("AI provider returned an empty response.")

    cleaned = raw_text.strip()
    fence_match = _CODE_FENCE_RE.match(cleaned)
    if fence_match:
        cleaned = fence_match.group(1).strip()

    try:
        parsed = json.loads(cleaned)
    except json.JSONDecodeError as exc:
        raise AIProviderError("AI provider returned malformed JSON.") from exc

    if not isinstance(parsed, dict):
        raise AIProviderError("AI provider JSON response must be an object.")

    try:
        return GeneratedRecipePayload.model_validate(parsed)
    except ValidationError as exc:
        raise AIProviderError(f"AI provider JSON failed recipe schema validation: {exc}") from exc


class AIProvider(ABC):
    """Provider-agnostic AI interface used by Andaaz Se services."""

    @property
    @abstractmethod
    def provider_name(self) -> str:
        """Identifier of the active provider (e.g., 'gemini', 'bedrock')."""

    @abstractmethod
    def generate_text(
        self,
        *,
        prompt: str,
        system_prompt: Optional[str] = None,
        images: Optional[list[VideoFrameInput]] = None,
        max_tokens: int = 2048,
        temperature: float = 0.2,
    ) -> AITextResponse:
        """Generate text (optionally with image frames) using the configured AI model."""

    @abstractmethod
    def generate_structured_recipe(
        self,
        *,
        recipe_name: str,
        cook_name: str,
        language: str,
        transcript_text: str,
        frames: Optional[list[VideoFrameInput]] = None,
    ) -> GeneratedRecipePayload:
        """Analyze transcript + video frames and return a validated GeneratedRecipePayload."""
