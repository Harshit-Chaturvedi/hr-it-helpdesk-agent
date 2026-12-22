"""FastAPI application exposing /health and multi-company JWT-authenticated /chat."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import Depends, FastAPI, File, Header, HTTPException, Request, UploadFile, status
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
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
    delete_employee_data_db,
    get_employee_profile_db,
    get_leave_balance_db,
    list_employees_db,
    list_open_tickets_db,
    validate_company_id,
    validate_employee_id,
)
from src.helpdesk.portal.branding import (
    CompanyBranding,
    get_company_branding,
    load_company_branding_registry,
)
from src.helpdesk.rag.upload import (
    MAX_POLICY_FILE_BYTES,
    PolicyUploadError,
    upload_and_index_policy,
)

MIN_JWT_SECRET_BYTES = 32
WIDGET_JS_PATH = Path(__file__).resolve().parent / "static" / "widget.js"


def _validate_allowed_origins(
    raw_origins: dict[str, list[str]] | None,
    company_ids: set[str],
) -> tuple[dict[str, list[str]], list[str]]:
    """Validate per-company CORS origins and forbid wildcard '*'."""
    per_company: dict[str, list[str]] = {cid: [] for cid in company_ids}
    union: list[str] = []
    if not raw_origins:
        return per_company, union

    for raw_cid, origins in raw_origins.items():
        cid = validate_company_id(raw_cid)
        cleaned: list[str] = []
        for origin in origins:
            norm = origin.strip().rstrip("/")
            if norm == "*" or "*" in norm:
                raise RuntimeError(
                    f"Wildcard origin '{origin}' is forbidden in COMPANY_ALLOWED_ORIGINS."
                )
            if norm:
                cleaned.append(norm)
                if norm not in union:
                    union.append(norm)
        per_company[cid] = cleaned
    return per_company, union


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
    company_allowed_origins: dict[str, list[str]] | None = None,
    jwt_issuer: str | None = None,
    jwt_audience: str | None = None,
    policies_dir: Path | str | None = None,
    chroma_persist_dir: Path | str | None = None,
    audit_log_path: Path | str | None = None,
    db: DatabaseManager | None = None,
    rate_limit_per_user: int | None = None,
    rate_limit_per_company: int | None = None,
    rate_limit_window_seconds: int | None = None,
    branding_registry: dict[str, CompanyBranding] | None = None,
) -> FastAPI:
    """Create and configure the multi-company FastAPI application."""
    resolved_secrets = _validate_company_secrets(
        company_secrets if company_secrets is not None else settings.get_company_jwt_secrets()
    )
    resolved_origins, union_origins = _validate_allowed_origins(
        company_allowed_origins
        if company_allowed_origins is not None
        else settings.get_company_allowed_origins(),
        set(resolved_secrets.keys()),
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
    resolved_branding = (
        branding_registry
        if branding_registry is not None
        else load_company_branding_registry(settings.company_branding_file)
    )

    app = FastAPI(
        title="HR & IT Helpdesk AI Agent API",
        version="0.2.0",
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=union_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type"],
        expose_headers=["Retry-After"],
    )

    def get_current_session(
        request: Request,
        authorization: str | None = Header(default=None),
    ) -> SessionContext:
        if not authorization or not authorization.lower().startswith("bearer "):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Missing or malformed Authorization Bearer header.",
                headers={"WWW-Authenticate": "Bearer"},
            )
        token = authorization[7:].strip()
        session = verify_jwt_token(
            token,
            company_secrets=resolved_secrets,
            issuer=resolved_issuer,
            audience=resolved_audience,
        )
        origin = request.headers.get("origin")
        if origin is not None:
            norm_origin = origin.strip().rstrip("/")
            allowed_for_company = resolved_origins.get(session.company_id, [])
            if norm_origin not in allowed_for_company:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Origin is not allowed for this company.",
                )
        return session

    def _require_verified_hr(session: SessionContext, action: str) -> None:
        if session.role != UserRole.HR:
            audit_logger.log_event(
                company_id=session.company_id,
                employee_id=session.employee_id,
                role=session.role.value,
                action=action,
                outcome="denied",
            )
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only HR users may perform this action.",
            )
        profile = get_employee_profile_db(
            session.employee_id,
            company_id=session.company_id,
            db=db,
        )
        if profile is None or profile.role.lower() != UserRole.HR.value:
            audit_logger.log_event(
                company_id=session.company_id,
                employee_id=session.employee_id,
                role=session.role.value,
                action=action,
                outcome="denied",
            )
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Caller is not an active HR user in this company.",
            )

    def _require_verified_it_or_hr(session: SessionContext, action: str) -> None:
        if session.role not in (UserRole.IT_ADMIN, UserRole.HR):
            audit_logger.log_event(
                company_id=session.company_id,
                employee_id=session.employee_id,
                role=session.role.value,
                action=action,
                outcome="denied",
            )
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only IT Admin or HR users may perform this action.",
            )
        profile = get_employee_profile_db(
            session.employee_id,
            company_id=session.company_id,
            db=db,
        )
        if profile is None or profile.role.lower() not in (
            UserRole.IT_ADMIN.value,
            UserRole.HR.value,
        ):
            audit_logger.log_event(
                company_id=session.company_id,
                employee_id=session.employee_id,
                role=session.role.value,
                action=action,
                outcome="denied",
            )
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Caller is not an active IT Admin or HR user in this company.",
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

    @app.get("/branding")
    async def get_branding(
        session: SessionContext = Depends(get_current_session),
    ) -> dict[str, Any]:
        """Return branding ONLY for the caller's verified JWT company_id."""
        branding = get_company_branding(session.company_id, resolved_branding)
        return branding.model_dump()

    @app.get("/widget.js")
    def widget_script() -> FileResponse:
        return FileResponse(WIDGET_JS_PATH, media_type="application/javascript")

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
        await run_in_threadpool(_require_verified_hr, session, "policy_upload")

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
    async def get_usage(session: SessionContext = Depends(get_current_session)) -> dict[str, Any]:
        await run_in_threadpool(_require_verified_hr, session, "usage_read")
        audit_logger.log_event(
            company_id=session.company_id,
            employee_id=session.employee_id,
            role=session.role.value,
            action="usage_read",
            outcome="success",
        )
        return usage_tracker.get_company_usage(session.company_id)

    @app.get("/audit-logs")
    async def get_audit_logs(
        limit: int = 100,
        session: SessionContext = Depends(get_current_session),
    ) -> dict[str, Any]:
        await run_in_threadpool(_require_verified_hr, session, "audit_read")
        bounded_limit = max(1, min(limit, 500))
        events = audit_logger.read_company_events(session.company_id, limit=bounded_limit)
        return {"company_id": session.company_id, "events": events}

    @app.get("/me/summary")
    async def get_me_summary(
        session: SessionContext = Depends(get_current_session),
    ) -> dict[str, Any]:
        """Return only the authenticated caller's own profile, leave balance, and open tickets."""

        def _load_summary() -> dict[str, Any]:
            profile = get_employee_profile_db(
                session.employee_id,
                company_id=session.company_id,
                db=db,
            )
            if profile is None:
                audit_logger.log_event(
                    company_id=session.company_id,
                    employee_id=session.employee_id,
                    role=session.role.value,
                    action="me_summary",
                    outcome="denied",
                )
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Caller is not an active employee in this company.",
                )
            leave = get_leave_balance_db(
                session.employee_id,
                company_id=session.company_id,
                db=db,
            )
            open_tickets = list_open_tickets_db(
                session.employee_id,
                company_id=session.company_id,
                db=db,
            )
            audit_logger.log_event(
                company_id=session.company_id,
                employee_id=session.employee_id,
                role=session.role.value,
                action="me_summary",
                outcome="success",
            )
            return {
                "company_id": session.company_id,
                "profile": {
                    "employee_id": profile.employee_id,
                    "name": profile.name,
                    "department": profile.department,
                    "role": profile.role,
                    "join_date": profile.join_date,
                },
                "leave_balance": (
                    {
                        "annual_leave": leave.annual_leave,
                        "sick_leave": leave.sick_leave,
                        "casual_leave": leave.casual_leave,
                        "updated_at": leave.updated_at,
                    }
                    if leave is not None
                    else None
                ),
                "open_tickets": [
                    {
                        "ticket_id": t.ticket_id,
                        "issue_type": t.issue_type,
                        "status": t.status,
                        "priority": t.priority,
                        "description": t.description,
                        "created_at": t.created_at,
                    }
                    for t in open_tickets
                ],
            }

        return await run_in_threadpool(_load_summary)

    @app.get("/hr/team-overview")
    async def get_hr_team_overview(
        session: SessionContext = Depends(get_current_session),
    ) -> dict[str, Any]:
        """Return company-scoped team overview for DB-verified HR callers only."""

        def _load_team_overview() -> dict[str, Any]:
            _require_verified_hr(session, "team_overview")
            employees = list_employees_db(company_id=session.company_id, db=db)
            dept_counts: dict[str, int] = {}
            low_leave: list[dict[str, Any]] = []
            roster: list[dict[str, Any]] = []
            for emp in employees:
                dept_counts[emp.department] = dept_counts.get(emp.department, 0) + 1
                leave = get_leave_balance_db(
                    emp.employee_id,
                    company_id=session.company_id,
                    db=db,
                )
                annual = leave.annual_leave if leave is not None else 0
                sick = leave.sick_leave if leave is not None else 0
                casual = leave.casual_leave if leave is not None else 0
                if leave is not None and annual <= 3:
                    low_leave.append(
                        {
                            "employee_id": emp.employee_id,
                            "name": emp.name,
                            "department": emp.department,
                            "annual_leave": annual,
                        }
                    )
                roster.append(
                    {
                        "employee_id": emp.employee_id,
                        "name": emp.name,
                        "department": emp.department,
                        "role": emp.role,
                        "annual_leave": annual,
                        "sick_leave": sick,
                        "casual_leave": casual,
                    }
                )
            audit_logger.log_event(
                company_id=session.company_id,
                employee_id=session.employee_id,
                role=session.role.value,
                action="team_overview",
                outcome="success",
            )
            return {
                "company_id": session.company_id,
                "employee_count": len(employees),
                "department_breakdown": dict(sorted(dept_counts.items())),
                "low_leave_employees": low_leave,
                "roster": roster,
            }

        return await run_in_threadpool(_load_team_overview)

    @app.get("/it/ticket-queue")
    async def get_it_ticket_queue(
        session: SessionContext = Depends(get_current_session),
    ) -> dict[str, Any]:
        """Return company-scoped IT ticket queue for DB-verified IT Admin or HR callers."""

        def _load_ticket_queue() -> dict[str, Any]:
            _require_verified_it_or_hr(session, "ticket_queue")
            clean_cid = validate_company_id(session.company_id)
            manager = db or DatabaseManager()
            count_rows = manager.execute_read_query(
                "SELECT status, COUNT(*) AS cnt FROM it_tickets "
                "WHERE company_id = ? GROUP BY status",
                (clean_cid,),
            )
            summary: dict[str, int] = {
                "OPEN": 0,
                "IN_PROGRESS": 0,
                "RESOLVED": 0,
                "CLOSED": 0,
            }
            total = 0
            for row in count_rows:
                st = str(row.get("status", "")).upper()
                cnt = int(row.get("cnt", 0))
                total += cnt
                if st in summary:
                    summary[st] = cnt
            summary["total"] = total

            active_tickets = list_open_tickets_db(company_id=clean_cid, db=db)
            audit_logger.log_event(
                company_id=session.company_id,
                employee_id=session.employee_id,
                role=session.role.value,
                action="ticket_queue",
                outcome="success",
            )
            return {
                "company_id": clean_cid,
                "summary": summary,
                "active_tickets": [
                    {
                        "ticket_id": t.ticket_id,
                        "employee_id": t.employee_id,
                        "issue_type": t.issue_type,
                        "status": t.status,
                        "priority": t.priority,
                        "description": t.description,
                        "created_at": t.created_at,
                    }
                    for t in active_tickets
                ],
            }

        return await run_in_threadpool(_load_ticket_queue)

    @app.delete("/employees/{employee_id}")
    async def delete_employee(
        employee_id: str,
        session: SessionContext = Depends(get_current_session),
    ) -> dict[str, Any]:
        await run_in_threadpool(_require_verified_hr, session, "delete_employee")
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

    return app
