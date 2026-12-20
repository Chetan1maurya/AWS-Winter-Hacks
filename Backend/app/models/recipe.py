import re
from datetime import datetime, timezone
from enum import StrEnum
from typing import Optional
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field, field_validator

RECIPE_NAME_MAX_LENGTH = 120
REVIEW_COMMENT_MAX_LENGTH = 1000
_HTML_TAG_RE = re.compile(r"<[^>]+>")


def validate_recipe_name(value: str) -> str:
    """Trim whitespace, reject empty/whitespace-only names, and enforce max length."""
    if not isinstance(value, str):
        raise ValueError("Recipe name must be a string.")
    trimmed = value.strip()
    if not trimmed:
        raise ValueError("Recipe name must not be empty or whitespace only.")
    if len(trimmed) > RECIPE_NAME_MAX_LENGTH:
        raise ValueError(
            f"Recipe name must not exceed {RECIPE_NAME_MAX_LENGTH} characters."
        )
    return trimmed


def sanitize_review_comment(value: str) -> str:
    """Strip HTML tags, control characters, and surrounding whitespace from review comments."""
    if not isinstance(value, str):
        raise ValueError("Comment must be a string.")
    no_html = _HTML_TAG_RE.sub("", value)
    cleaned = "".join(ch for ch in no_html if ch == "\n" or ord(ch) >= 32).strip()
    if not cleaned:
        raise ValueError("Comment must not be empty or whitespace only.")
    if len(cleaned) > REVIEW_COMMENT_MAX_LENGTH:
        raise ValueError(
            f"Comment must not exceed {REVIEW_COMMENT_MAX_LENGTH} characters."
        )
    return cleaned


class RecipeStatus(StrEnum):
    UPLOADED = "uploaded"
    TRANSCRIBING = "transcribing"
    ANALYZING = "analyzing"
    GENERATING = "generating"
    REVIEW = "review"
    APPROVED = "approved"
    FAILED = "failed"


class RecipeVisibility(StrEnum):
    PUBLIC = "public"
    PRIVATE = "private"


class LanguageOption(StrEnum):
    HINDI = "Hindi"
    ENGLISH = "English"
    AUTOMATIC = "Automatic"


class IngredientItem(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)
    quantity: str = Field(default="", max_length=100)
    notes: str = Field(default="", max_length=300)


class RecipeStep(BaseModel):
    step_number: int = Field(..., ge=1)
    title: str = Field(default="", max_length=200)
    description: str = Field(..., min_length=1)
    timestamp: str = Field(default="", max_length=32)
    visual_cue: str = Field(default="", max_length=500)


class VisualCueItem(BaseModel):
    timestamp: str = Field(default="", max_length=32)
    cue: str = Field(..., min_length=1, max_length=500)


class UploadUrlRequest(BaseModel):
    file_name: str = Field(..., min_length=1, max_length=255)
    content_type: str = Field(..., min_length=1, max_length=120)
    file_size: int
    file_header_base64: str = Field(..., min_length=4, max_length=1024)

    @field_validator("file_name")
    @classmethod
    def sanitize_file_name(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned or "/" in cleaned or "\\" in cleaned:
            raise ValueError("file_name must be a valid filename without directory paths.")
        return cleaned


class MultipartPartUrl(BaseModel):
    part_number: int = Field(..., ge=1)
    upload_url: str


class UploadUrlResponse(BaseModel):
    recipe_id: UUID
    video_s3_key: str
    upload_mode: str = Field(description="'single' for PUT presigned URL, 'multipart' for large files")
    upload_url: Optional[str] = None
    upload_id: Optional[str] = None
    part_urls: list[MultipartPartUrl] = Field(default_factory=list)
    part_size_bytes: Optional[int] = None
    expires_in_seconds: int


class CreateRecipeRequest(BaseModel):
    recipe_id: Optional[UUID] = None
    recipe_name: str
    cook_name: str = Field(..., min_length=1, max_length=150)
    language: LanguageOption = LanguageOption.AUTOMATIC
    visibility: RecipeVisibility = RecipeVisibility.PRIVATE
    video_s3_key: str = Field(..., min_length=1, max_length=512)
    transcript_s3_key: Optional[str] = Field(default=None, max_length=512)

    @field_validator("recipe_name")
    @classmethod
    def check_recipe_name(cls, value: str) -> str:
        return validate_recipe_name(value)

    @field_validator("cook_name", "video_s3_key")
    @classmethod
    def strip_non_empty(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("Field cannot be blank.")
        return stripped


class UpdateRecipeRequest(BaseModel):
    recipe_name: Optional[str] = None
    cook_name: Optional[str] = Field(default=None, min_length=1, max_length=150)
    description: Optional[str] = Field(default=None, max_length=1000)
    prep_time: Optional[str] = Field(default=None, max_length=100)
    cook_time: Optional[str] = Field(default=None, max_length=100)
    language: Optional[LanguageOption] = None
    transcript_s3_key: Optional[str] = Field(default=None, max_length=512)
    transcript_text: Optional[str] = None
    ingredients: Optional[list[IngredientItem]] = None
    steps: Optional[list[RecipeStep]] = None
    traditional_tips: Optional[list[str]] = None
    visual_cues: Optional[list[VisualCueItem]] = None
    missing_information: Optional[list[str]] = None

    @field_validator("recipe_name")
    @classmethod
    def check_recipe_name(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        return validate_recipe_name(value)

    @field_validator("cook_name")
    @classmethod
    def strip_cook_name(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        stripped = value.strip()
        if not stripped:
            raise ValueError("cook_name must not be empty or whitespace only.")
        return stripped


class UpdateVisibilityRequest(BaseModel):
    visibility: RecipeVisibility


class RecipeRecord(BaseModel):
    model_config = ConfigDict(use_enum_values=True)

    recipe_id: UUID = Field(default_factory=uuid4)
    user_id: str
    recipe_name: str
    cook_name: str
    description: str = ""
    prep_time: str = ""
    cook_time: str = ""
    language: LanguageOption = LanguageOption.AUTOMATIC
    visibility: RecipeVisibility = RecipeVisibility.PRIVATE
    video_s3_key: str
    transcript_s3_key: Optional[str] = None
    transcript_text: Optional[str] = None
    ingredients: list[IngredientItem] = Field(default_factory=list)
    steps: list[RecipeStep] = Field(default_factory=list)
    traditional_tips: list[str] = Field(default_factory=list)
    visual_cues: list[VisualCueItem] = Field(default_factory=list)
    missing_information: list[str] = Field(default_factory=list)
    status: RecipeStatus = RecipeStatus.UPLOADED
    error_message: Optional[str] = None
    average_rating: float = 0.0
    review_count: int = 0
    published_at: Optional[datetime] = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    @field_validator("recipe_name")
    @classmethod
    def check_recipe_name(cls, value: str) -> str:
        return validate_recipe_name(value)


class RecipeDetailResponse(RecipeRecord):
    playback_url: Optional[str] = None
    is_owner: bool = False


class RecipeStatusResponse(BaseModel):
    model_config = ConfigDict(use_enum_values=True)

    recipe_id: UUID
    status: RecipeStatus
    progress: int = Field(..., ge=0, le=100)
    message: str
    error_message: Optional[str] = None
    updated_at: datetime


class RecipeListResponse(BaseModel):
    recipes: list[RecipeRecord]
    total: int
    limit: int = 20
    offset: int = 0
    next_offset: Optional[int] = None


class CreateReviewRequest(BaseModel):
    rating: int = Field(..., ge=1, le=5)
    comment: str

    @field_validator("comment")
    @classmethod
    def check_comment(cls, value: str) -> str:
        return sanitize_review_comment(value)


class UpdateReviewRequest(BaseModel):
    rating: Optional[int] = Field(default=None, ge=1, le=5)
    comment: Optional[str] = None

    @field_validator("comment")
    @classmethod
    def check_comment(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        return sanitize_review_comment(value)


class ReviewRecord(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    recipe_id: UUID
    user_id: str
    rating: int = Field(..., ge=1, le=5)
    comment: str
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class ReviewListResponse(BaseModel):
    reviews: list[ReviewRecord]
    total: int
    average_rating: float
    review_count: int


class HealthResponse(BaseModel):
    status: str
    service: str
    version: str
    environment: str
    repository_backend: str
    timestamp: datetime
