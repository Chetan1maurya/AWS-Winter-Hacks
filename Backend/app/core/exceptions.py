from fastapi import FastAPI, Request, status
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.core.logging import get_logger

logger = get_logger(__name__)


class AppError(Exception):
    """Base domain exception with HTTP status code and machine-readable code."""

    def __init__(
        self,
        message: str,
        status_code: int = status.HTTP_500_INTERNAL_SERVER_ERROR,
        code: str = "internal_error",
    ) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.code = code


class AuthenticationError(AppError):
    def __init__(self, message: str = "Authentication credentials were not provided or are invalid.") -> None:
        super().__init__(
            message=message,
            status_code=status.HTTP_401_UNAUTHORIZED,
            code="unauthorized",
        )


class RecipeForbiddenError(AppError):
    def __init__(self, recipe_id: str) -> None:
        super().__init__(
            message=f"You do not have permission to access recipe '{recipe_id}'.",
            status_code=status.HTTP_403_FORBIDDEN,
            code="forbidden",
        )


class RecipeNotFoundError(AppError):
    def __init__(self, recipe_id: str) -> None:
        super().__init__(
            message=f"Recipe '{recipe_id}' was not found.",
            status_code=status.HTTP_404_NOT_FOUND,
            code="recipe_not_found",
        )


class ReviewNotFoundError(AppError):
    def __init__(self, review_id: str) -> None:
        super().__init__(
            message=f"Review '{review_id}' was not found.",
            status_code=status.HTTP_404_NOT_FOUND,
            code="review_not_found",
        )


class ReviewForbiddenError(AppError):
    def __init__(self, message: str = "You do not have permission to perform this review action.") -> None:
        super().__init__(
            message=message,
            status_code=status.HTTP_403_FORBIDDEN,
            code="review_forbidden",
        )


class DuplicateReviewError(AppError):
    def __init__(self, recipe_id: str) -> None:
        super().__init__(
            message=f"You have already reviewed recipe '{recipe_id}'.",
            status_code=status.HTTP_409_CONFLICT,
            code="duplicate_review",
        )


class FileValidationError(AppError):
    def __init__(self, message: str) -> None:
        super().__init__(
            message=message,
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            code="invalid_file",
        )


class InvalidStatusTransitionError(AppError):
    def __init__(self, current_status: str, target_status: str) -> None:
        super().__init__(
            message=f"Cannot transition recipe status from '{current_status}' to '{target_status}'.",
            status_code=status.HTTP_409_CONFLICT,
            code="invalid_status_transition",
        )


class StorageServiceError(AppError):
    def __init__(self, message: str) -> None:
        super().__init__(
            message=message,
            status_code=status.HTTP_502_BAD_GATEWAY,
            code="storage_error",
        )


class TranscribeServiceError(AppError):
    def __init__(self, message: str) -> None:
        super().__init__(
            message=message,
            status_code=status.HTTP_502_BAD_GATEWAY,
            code="transcribe_error",
        )


class AIConfigurationError(AppError):
    def __init__(self, message: str) -> None:
        super().__init__(
            message=message,
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            code="ai_configuration_error",
        )


class AIProviderError(AppError):
    def __init__(
        self,
        message: str,
        status_code: int = status.HTTP_502_BAD_GATEWAY,
        code: str = "ai_provider_error",
    ) -> None:
        super().__init__(
            message=message,
            status_code=status_code,
            code=code,
        )


class BedrockServiceError(AIProviderError):
    def __init__(self, message: str, status_code: int = status.HTTP_502_BAD_GATEWAY) -> None:
        super().__init__(
            message=message,
            status_code=status_code,
            code="bedrock_error",
        )


class VideoProcessingError(AppError):
    def __init__(self, message: str) -> None:
        super().__init__(
            message=message,
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            code="video_processing_error",
        )


class DatabaseServiceError(AppError):
    def __init__(self, message: str) -> None:
        super().__init__(
            message=message,
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            code="database_error",
        )


def register_exception_handlers(app: FastAPI) -> None:
    """Register global exception handlers on the FastAPI application."""

    @app.exception_handler(AppError)
    async def handle_app_error(request: Request, exc: AppError) -> JSONResponse:
        logger.warning(
            "Domain error handled",
            extra={
                "code": exc.code,
                "status_code": exc.status_code,
                "path": request.url.path,
                "detail": exc.message,
            },
        )
        return JSONResponse(
            status_code=exc.status_code,
            content={"error": {"code": exc.code, "message": exc.message}, "detail": exc.message},
        )

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        encoded_errors = jsonable_encoder(exc.errors())
        logger.warning(
            "Request validation failed",
            extra={"path": request.url.path, "errors": encoded_errors},
        )
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            content={
                "error": {
                    "code": "validation_error",
                    "message": "Request validation failed.",
                    "fields": encoded_errors,
                },
                "detail": encoded_errors,
            },
        )

    @app.exception_handler(Exception)
    async def handle_unexpected_error(request: Request, exc: Exception) -> JSONResponse:
        logger.exception(
            "Unhandled server exception",
            extra={"path": request.url.path},
        )
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={
                "error": {
                    "code": "internal_server_error",
                    "message": "An unexpected internal error occurred.",
                },
                "detail": "An unexpected internal error occurred.",
            },
        )
