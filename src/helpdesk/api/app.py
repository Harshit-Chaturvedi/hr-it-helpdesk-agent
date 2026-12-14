"""FastAPI application exposing /health and JWT-authenticated /chat endpoints."""

from __future__ import annotations

from typing import Any

from fastapi import Depends, FastAPI, Header, HTTPException, status
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, ConfigDict, Field

from src.helpdesk.agent.graph import HelpdeskAgent
from src.helpdesk.agent.logging import logger
from src.helpdesk.api.auth import verify_jwt_token
from src.helpdesk.config import settings
from src.helpdesk.contracts import SessionContext

MIN_JWT_SECRET_BYTES = 32


class ChatRequest(BaseModel):
    """Chat payload. Any client-supplied identity fields are ignored."""

    model_config = ConfigDict(extra="ignore")
    query: str = Field(..., min_length=1, max_length=4000)


class ChatResponse(BaseModel):
    """Authenticated chat response."""

    response: str
    employee_id: str
    role: str


def _validate_jwt_secret(secret: str | None) -> str:
    if not secret or not secret.strip() or secret.strip() == "your_jwt_signing_secret_here":
        raise RuntimeError(
            "JWT_SECRET must be configured in environment/.env before starting the Helpdesk API."
        )
    cleaned = secret.strip()
    if len(cleaned.encode("utf-8")) < MIN_JWT_SECRET_BYTES:
        raise RuntimeError(
            f"JWT_SECRET must be at least {MIN_JWT_SECRET_BYTES} bytes long."
        )
    return cleaned


def create_app(
    *,
    agent: HelpdeskAgent | None = None,
    jwt_secret: str | None = None,
    jwt_issuer: str | None = None,
    jwt_audience: str | None = None,
) -> FastAPI:
    """Create and configure the FastAPI application.

    Refuses to start if JWT_SECRET is missing or left as the example placeholder.
    """
    resolved_secret = _validate_jwt_secret(
        jwt_secret if jwt_secret is not None else settings.jwt_secret
    )
    resolved_issuer = jwt_issuer or settings.jwt_issuer
    resolved_audience = jwt_audience or settings.jwt_audience
    helpdesk_agent = agent or HelpdeskAgent()

    app = FastAPI(
        title="HR & IT Helpdesk AI Agent API",
        version="0.1.0",
    )

    def get_current_session(
        authorization: str | None = Header(default=None),
    ) -> SessionContext:
        if not authorization or not authorization.lower().startswith("bearer "):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Missing or malformed Authorization Bearer header.",
                headers={"WWW-Authenticate": "Bearer"},
            )
        token = authorization[7:].strip()
        return verify_jwt_token(
            token,
            secret=resolved_secret,
            issuer=resolved_issuer,
            audience=resolved_audience,
        )

    @app.get("/health")
    def health() -> dict[str, Any]:
        return {"status": "ok"}

    @app.post("/chat", response_model=ChatResponse)
    async def chat(
        body: ChatRequest,
        session: SessionContext = Depends(get_current_session),
    ) -> ChatResponse:
        # Each request receives its own isolated SessionContext from the verified JWT.
        try:
            reply = await run_in_threadpool(
                helpdesk_agent.ask,
                body.query,
                employee_id=session.employee_id,
                role=session.role,
            )
        except Exception as exc:
            logger.error("Chat execution failed (%s): %s", type(exc).__name__, exc)
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Service temporarily unavailable. Please try again later.",
            ) from exc

        return ChatResponse(
            response=reply,
            employee_id=session.employee_id,
            role=session.role.value,
        )

    return app
