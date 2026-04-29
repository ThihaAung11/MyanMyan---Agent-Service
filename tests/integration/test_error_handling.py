from fastapi import FastAPI
from fastapi.testclient import TestClient

from src.infrastructure.observability.errors import register_exception_handlers
from src.infrastructure.observability.middleware import RequestContextMiddleware
from src.shared.errors import AppError


def make_test_app() -> FastAPI:
    app = FastAPI()
    app.add_middleware(RequestContextMiddleware)
    register_exception_handlers(app)

    @app.get("/known-error")
    async def known_error() -> None:
        raise AppError(
            message="Order not found",
            code="order_not_found",
            status_code=404,
        )

    @app.get("/unexpected-error")
    async def unexpected_error() -> None:
        raise ValueError("database password leaked here")

    return app


def test_app_error_returns_stable_error_response() -> None:
    response = TestClient(make_test_app()).get(
        "/known-error",
        headers={"X-Request-ID": "request-123"},
    )

    assert response.status_code == 404
    assert response.headers["X-Request-ID"] == "request-123"
    assert response.json() == {
        "error": {
            "code": "order_not_found",
            "message": "Order not found",
            "request_id": "request-123",
        }
    }


def test_unexpected_error_hides_internal_details() -> None:
    client = TestClient(make_test_app(), raise_server_exceptions=False)

    response = client.get("/unexpected-error", headers={"X-Request-ID": "request-456"})

    assert response.status_code == 500
    assert response.headers["X-Request-ID"] == "request-456"
    assert response.json() == {
        "error": {
            "code": "internal_server_error",
            "message": "Internal server error",
            "request_id": "request-456",
        }
    }
