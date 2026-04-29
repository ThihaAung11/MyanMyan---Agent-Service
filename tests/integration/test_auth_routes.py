from apps.api.main import app


def test_auth_routes_are_registered() -> None:
    paths = {route.path for route in app.routes}

    assert "/api/v1/auth/register" in paths
    assert "/api/v1/auth/login" in paths
    assert "/api/v1/auth/forgot-password" in paths
    assert "/api/v1/auth/google" in paths
    assert "/api/v1/auth/google/callback" in paths
    assert "/api/v1/auth/me" in paths
    assert "/health" in paths


def test_auth_required_response_uses_error_shape() -> None:
    from fastapi.testclient import TestClient

    response = TestClient(app).get("/api/v1/auth/me", headers={"X-Request-ID": "auth-1"})

    assert response.status_code == 401
    assert response.headers["X-Request-ID"] == "auth-1"
    assert response.json() == {
        "error": {
            "code": "http_error",
            "message": "Authentication required",
            "request_id": "auth-1",
        }
    }
