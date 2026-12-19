from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes.auth import router as auth_router
from app.api.routes.health import router as health_router
from app.api.routes.recipes import router as recipes_router
from app.core.config import get_settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import configure_logging, recipe_id_ctx, request_id_ctx


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging(
        settings.log_level,
        enable_cloudwatch=settings.enable_cloudwatch_logging,
        cloudwatch_log_group=settings.cloudwatch_log_group,
        cloudwatch_log_stream=settings.cloudwatch_log_stream,
        aws_region=settings.aws_region,
    )

    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description="Backend API for Andaaz Se family recipe preservation.",
    )

    @app.middleware("http")
    async def attach_request_id(request: Request, call_next):
        req_id = request.headers.get("X-Request-ID") or str(uuid4())
        req_token = request_id_ctx.set(req_id)
        recipe_token = recipe_id_ctx.set(None)
        try:
            response = await call_next(request)
            response.headers["X-Request-ID"] = req_id
            return response
        finally:
            request_id_ctx.reset(req_token)
            recipe_id_ctx.reset(recipe_token)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    register_exception_handlers(app)
    app.include_router(health_router)
    app.include_router(auth_router)
    app.include_router(recipes_router)

    return app


app = create_app()
