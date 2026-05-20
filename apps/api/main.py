from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from apps.api.middleware.auth_context import AuthContextMiddleware
from apps.api.routes.v1.agent_settings import router as agent_settings_router
from apps.api.routes.v1.auth import router as auth_router
from apps.api.routes.v1.business_documents import router as business_documents_router
from apps.api.routes.v1.business_items import router as business_items_router
from apps.api.routes.v1.businesses import router as business_router
from apps.api.routes.v1.quick_answers import router as quick_answers_router
from src.infrastructure.observability.error_monitoring import error_monitor
from src.infrastructure.observability.errors import register_exception_handlers
from src.infrastructure.observability.logging import configure_logging
from src.infrastructure.observability.middleware import RequestContextMiddleware
from src.shared.config import get_settings


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging()
    error_monitor.initialize()

    app = FastAPI(title=settings.app_name, version=settings.api_version)
    register_exception_handlers(app)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.add_middleware(RequestContextMiddleware)
    app.add_middleware(AuthContextMiddleware)
    app.include_router(auth_router, prefix="/api/v1/auth", tags=["auth"])
    app.include_router(business_router, prefix="/api/v1/businesses", tags=["businesses"])
    app.include_router(
        business_items_router,
        prefix="/api/v1/businesses",
        tags=["business items"],
    )
    app.include_router(
        business_documents_router,
        prefix="/api/v1/businesses",
        tags=["business documents"],
    )
    app.include_router(
        agent_settings_router,
        prefix="/api/v1/businesses",
        tags=["agent settings"],
    )
    app.include_router(
        quick_answers_router,
        prefix="/api/v1/businesses",
        tags=["quick answers"],
    )

    @app.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    return app


app = create_app()
