from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request

from src.infrastructure.auth.jwt import JwtTokenService


class AuthContextMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        request.state.principal = None
        auth_header = request.headers.get("authorization", "")
        scheme, _, token = auth_header.partition(" ")

        if scheme.lower() == "bearer" and token:
            request.state.principal = JwtTokenService().verify_access_token(token)

        return await call_next(request)
