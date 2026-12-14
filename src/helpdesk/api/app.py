"""FastAPI application exposing /health and multi-company JWT-authenticated /chat."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import Depends, FastAPI, File, Header, HTTPException, UploadFile, status
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, ConfigDict, Field

from src.helpdesk.agent.graph import HelpdeskAgent
from src.helpdesk.agent.logging import logger
from src.helpdesk.api.auth import verify_jwt_token
from src.helpdesk.api.governance import (
    AuditLogger,
    RateLimitExceededError,
    SlidingWindowRateLimiter,
    UsageTracker,
)
from src.helpdesk.config import settings
from src.helpdesk.contracts import SessionContext, UserRole
from src.helpdesk.mcp_server.db import (
    DatabaseManager,
    delete_company_data_db,
    delete_employee_data_db,
    validate_company_id,
    validate_employee_id,
)
from src.helpdesk.rag.upload import (
    MAX_POLICY_FILE_BYTES,
    PolicyUploadError,
    delete_company_vectors_and_files,
    upload_and_index_policy,
)

MIN_JWT_SECRET_BYTES = 32


class ChatRequest(BaseModel):
    """Chat payload. Any client-supplied identity or company fields are ignored."""

    model_config = ConfigDict(extra="ignore")
    query: str = Field(..., min_length=1, max_length=4000)


class ChatResponse(BaseModel):
    """Authenticated chat response."""

    response: str
    company_id: str
    employee_id: str
    role: str


def _validate_company_secrets(raw_secrets: dict[str, str] | None) -> dict[str, str]:
    if not raw_secrets:
        raise RuntimeError(
            "COMPANY_JWT_SECRETS must be configured with at least one company secret "
            "before starting the Helpdesk API."
        )

    validated: dict[str, str] = {}
    seen_secrets: dict[str, str] = {}
    for raw_cid, raw_secret in raw_secrets.items():
        try:
            cid = validate_company_id(raw_cid)
        except ValueError as exc:
            raise RuntimeError(f"Invalid company_id in COMPANY_JWT_SECRETS: {exc}") from exc

        cleaned = (raw_secret or "").strip()
        if not cleaned or cleaned == "your_jwt_signing_secret_here":
            raise RuntimeError(
                f"JWT signing secret for company '{cid}' must be set to a real secret."
            )
        if len(cleaned.encode("utf-8")) < MIN_JWT_SECRET_BYTES:
            raise RuntimeError(
                f"JWT secret for company '{cid}' must be at least {MIN_JWT_SECRET_BYTES} bytes."
            )
        if cleaned in seen_secrets:
            other = seen_secrets[cleaned]
            raise RuntimeError(
                f"Companies '{other}' and '{cid}' must not share the same JWT signing secret."
            )
        seen_secrets[cleaned] = cid
        validated[cid] = cleaned

    return validated


def create_app(
    *,
    agent: HelpdeskAgent | None = None,
    company_secrets: dict[str, str] | None = None,
    jwt_issuer: str | None = None,
    jwt_audience: str | None = None,
    policies_dir: Path | str | None = None,
    chroma_persist_dir: Path | str | None = None,
    audit_log_path: Path | str | None = None,
    db: DatabaseManager | None = None,
    rate_limit_per_user: int | None = None,
    rate_limit_per_company: int | None = None,
    rate_limit_window_seconds: int | None = None,
) -> FastAPI:
    """Create and configure the multi-company FastAPI application."""
    resolved_secrets = _validate_company_secrets(
        company_secrets if company_secrets is not None else settings.get_company_jwt_secrets()
    )
    resolved_issuer = jwt_issuer or settings.jwt_issuer
    resolved_audience = jwt_audience or settings.jwt_audience
    helpdesk_agent = agent or HelpdeskAgent()
    rate_limiter = SlidingWindowRateLimiter(
        user_limit=rate_limit_per_user or settings.rate_limit_per_user,
        company_limit=rate_limit_per_company or settings.rate_limit_per_company,
        window_seconds=rate_limit_window_seconds or settings.rate_limit_window_seconds,
    )
    usage_tracker = UsageTracker()
    audit_logger = AuditLogger(audit_log_path or settings.audit_log_path)

    app = FastAPI(
        title="HR & IT Helpdesk AI Agent API",
        version="0.2.0",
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
            company_secrets=resolved_secrets,
            issuer=resolved_issuer,
            audience=resolved_audience,
        )

    def _enforce_rate_limit(session: SessionContext, action: str) -> None:
        try:
            rate_limiter.check_and_record(
                company_id=session.company_id,
                employee_id=session.employee_id,
            )
        except RateLimitExceededError as exc:
            usage_tracker.record(
                company_id=session.company_id,
                employee_id=session.employee_id,
                action="rate_limited",
            )
            audit_logger.log_event(
                company_id=session.company_id,
                employee_id=session.employee_id,
                role=session.role.value,
                action=action,
                outcome="rate_limited",
            )
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=str(exc),
                headers={"Retry-After": str(exc.retry_after_seconds)},
            ) from exc

    @app.get("/health")
    def health() -> dict[str, Any]:
        return {"status": "ok"}

    @app.post("/chat", response_model=ChatResponse)
    async def chat(
        body: ChatRequest,
        session: SessionContext = Depends(get_current_session),
    ) -> ChatResponse:
        _enforce_rate_limit(session, "chat")
        # Each request receives its own isolated SessionContext from the verified JWT.
        try:
            reply = await run_in_threadpool(
                helpdesk_agent.ask,
                body.query,
                company_id=session.company_id,
                employee_id=session.employee_id,
                role=session.role,
            )
        except Exception as exc:
            # Never log raw exception message (may contain query text or personal data)
            logger.error(
                "[company=%s] Chat execution failed (%s)",
                session.company_id,
                type(exc).__name__,
            )
            usage_tracker.record(
                company_id=session.company_id,
                employee_id=session.employee_id,
                action="chat_error",
            )
            audit_logger.log_event(
                company_id=session.company_id,
                employee_id=session.employee_id,
                role=session.role.value,
                action="chat",
                outcome="error",
            )
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Service temporarily unavailable. Please try again later.",
            ) from exc

        usage_tracker.record(
            company_id=session.company_id,
            employee_id=session.employee_id,
            action="chat",
        )
        audit_logger.log_event(
            company_id=session.company_id,
            employee_id=session.employee_id,
            role=session.role.value,
            action="chat",
            outcome="success",
        )
        return ChatResponse(
            response=reply,
            company_id=session.company_id,
            employee_id=session.employee_id,
            role=session.role.value,
        )

    @app.post("/policies/upload")
    async def upload_policy(
        file: UploadFile = File(...),
        session: SessionContext = Depends(get_current_session),
    ) -> dict[str, Any]:
        if session.role != UserRole.HR:
            audit_logger.log_event(
                company_id=session.company_id,
                employee_id=session.employee_id,
                role=session.role.value,
                action="policy_upload",
                outcome="denied",
            )
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only HR users may upload company policy documents.",
            )

        _enforce_rate_limit(session, "policy_upload")
        raw = await file.read(MAX_POLICY_FILE_BYTES + 1)
        try:
            result = await run_in_threadpool(
                upload_and_index_policy,
                company_id=session.company_id,
                filename=file.filename,
                raw_bytes=raw,
                policies_dir=policies_dir,
                persist_dir=chroma_persist_dir,
            )
        except PolicyUploadError as exc:
            audit_logger.log_event(
                company_id=session.company_id,
                employee_id=session.employee_id,
                role=session.role.value,
                action="policy_upload",
                outcome="rejected",
            )
            raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc

        usage_tracker.record(
            company_id=session.company_id,
            employee_id=session.employee_id,
            action="policy_upload",
        )
        audit_logger.log_event(
            company_id=session.company_id,
            employee_id=session.employee_id,
            role=session.role.value,
            action="policy_upload",
            outcome="success",
        )
        return result

    @app.get("/usage")
    def get_usage(session: SessionContext = Depends(get_current_session)) -> dict[str, Any]:
        if session.role != UserRole.HR:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only HR users may view company usage metrics.",
            )
        audit_logger.log_event(
            company_id=session.company_id,
            employee_id=session.employee_id,
            role=session.role.value,
            action="usage_read",
            outcome="success",
        )
        return usage_tracker.get_company_usage(session.company_id)

    @app.get("/audit-logs")
    def get_audit_logs(
        limit: int = 100,
        session: SessionContext = Depends(get_current_session),
    ) -> dict[str, Any]:
        if session.role != UserRole.HR:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only HR users may view company audit logs.",
            )
        bounded_limit = max(1, min(limit, 500))
        events = audit_logger.read_company_events(session.company_id, limit=bounded_limit)
        return {"company_id": session.company_id, "events": events}

    @app.delete("/employees/{employee_id}")
    async def delete_employee(
        employee_id: str,
        session: SessionContext = Depends(get_current_session),
    ) -> dict[str, Any]:
        if session.role != UserRole.HR:
            audit_logger.log_event(
                company_id=session.company_id,
                employee_id=session.employee_id,
                role=session.role.value,
                action="delete_employee",
                outcome="denied",
            )
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only HR users may delete employee data.",
            )
        try:
            clean_target = validate_employee_id(employee_id)
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

        counts = await run_in_threadpool(
            delete_employee_data_db,
            clean_target,
            company_id=session.company_id,
            db=db,
        )
        if counts["employees_deleted"] == 0:
            audit_logger.log_event(
                company_id=session.company_id,
                employee_id=session.employee_id,
                role=session.role.value,
                action="delete_employee",
                outcome="not_found",
            )
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Employee '{clean_target}' not found in company '{session.company_id}'.",
            )

        audit_logger.log_event(
            company_id=session.company_id,
            employee_id=session.employee_id,
            role=session.role.value,
            action="delete_employee",
            outcome="success",
        )
        return {
            "company_id": session.company_id,
            "employee_id": clean_target,
            **counts,
        }

    @app.delete("/company")
    async def delete_company(
        session: SessionContext = Depends(get_current_session),
    ) -> dict[str, Any]:
        if session.role != UserRole.HR:
            audit_logger.log_event(
                company_id=session.company_id,
                employee_id=session.employee_id,
                role=session.role.value,
                action="delete_company",
                outcome="denied",
            )
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only HR users may delete company data.",
            )

        db_counts = await run_in_threadpool(
            delete_company_data_db,
            company_id=session.company_id,
            db=db,
        )
        rag_counts = await run_in_threadpool(
            delete_company_vectors_and_files,
            company_id=session.company_id,
            policies_dir=policies_dir,
            persist_dir=chroma_persist_dir,
        )
        audit_logger.log_event(
            company_id=session.company_id,
            employee_id=session.employee_id,
            role=session.role.value,
            action="delete_company",
            outcome="success",
        )
        return {
            "company_id": session.company_id,
            **db_counts,
            **rag_counts,
        }

    return app
