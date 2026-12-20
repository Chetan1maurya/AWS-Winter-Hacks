from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Environment-driven application configuration."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Andaaz Se API"
    app_version: str = "1.0.0"
    app_env: Literal["development", "staging", "production", "test"] = "development"
    log_level: str = "INFO"

    # Firebase Authentication (Google Sign-In only)
    firebase_project_id: str = ""
    firebase_credentials_path: str = ""
    firebase_service_account_json: str = ""

    # Storage / Repository
    repository_backend: Literal["local", "dynamodb"] = "local"
    local_storage_path: str = "./data/recipes.json"
    local_reviews_storage_path: str = "./data/reviews.json"
    dynamodb_table_name: str = "andaaz_se_recipes"
    dynamodb_user_index_name: str = "user_id-created_at-index"
    dynamodb_visibility_index_name: str = "visibility-created_at-index"
    dynamodb_reviews_table_name: str = "andaaz_se_reviews"

    # AI Provider ("gemini" or "bedrock")
    ai_provider: str = "gemini"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.5-flash-lite"

    # AWS S3 & Transcribe & Bedrock
    aws_region: str = "ap-south-2"
    s3_bucket_name: str = "andaaz-se-recordings"
    transcribe_output_bucket: str = ""
    bedrock_model_id: str = ""
    s3_presigned_url_expiry_seconds: int = Field(default=900, ge=60, le=3600)
    s3_playback_url_expiry_seconds: int = Field(default=300, ge=60, le=900)
    multipart_threshold_bytes: int = Field(default=100 * 1024 * 1024, ge=5 * 1024 * 1024)
    multipart_part_size_bytes: int = Field(default=10 * 1024 * 1024, ge=5 * 1024 * 1024)

    # Transcription backend (whisper = local faster-whisper on EC2, aws = Amazon Transcribe fallback)
    transcribe_backend: Literal["whisper", "aws"] = "whisper"
    whisper_model_size: str = "base"
    whisper_device: str = "cpu"
    whisper_compute_type: str = "int8"

    # CloudWatch Logging
    enable_cloudwatch_logging: bool = False
    cloudwatch_log_group: str = "/andaaz-se/backend"
    cloudwatch_log_stream: str = "api"

    # Upload validation
    max_upload_size_mb: int = Field(default=500, ge=1)
    allowed_file_extensions: tuple[str, ...] = ("mp4", "mov", "mp3", "wav")
    allowed_content_types: tuple[str, ...] = (
        "video/mp4",
        "video/quicktime",
        "audio/mpeg",
        "audio/mp3",
        "audio/wav",
        "audio/x-wav",
        "audio/wave",
    )

    # CORS
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    @property
    def max_upload_size_bytes(self) -> int:
        return self.max_upload_size_mb * 1024 * 1024

    @property
    def effective_transcribe_output_bucket(self) -> str:
        return self.transcribe_output_bucket.strip() or self.s3_bucket_name

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    """Return cached Settings instance."""
    return Settings()
