"""Demo-only SAMY WEB TECHNOLOGIES employee portal server (in-memory JWT)."""

from __future__ import annotations

import json
import os
from html import escape
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from fastapi import FastAPI, HTTPException, Query, Request, status
from fastapi.responses import FileResponse, HTMLResponse
from pydantic import BaseModel

from src.helpdesk.api.auth import mint_jwt_token
from src.helpdesk.config import settings
from src.helpdesk.portal.branding import get_company_branding, load_company_branding_registry
from src.helpdesk.portal.copy import (
    ACCESSIBILITY_LABELS,
    COMPANY_NAME,
    EMPTY_STATES,
    ERROR_MESSAGES,
    MASCOT_NAME,
    POLICY_LINKS,
    STATUS_LABELS,
    WELCOME_MESSAGES,
)
from src.helpdesk.portal.suggestions import get_follow_ups, get_suggestions_for_role

DEMO_TOKEN_TTL_SECONDS = 300
COMPANY_ID = "samy_web_technologies"
DEFAULT_EMPLOYEE_ID = "E102"
STATIC_DIR = Path(__file__).resolve().parent / "static"

DEMO_PERSONAS: dict[str, dict[str, dict[str, str]]] = {
    COMPANY_ID: {
        "E102": {"name": "Priya Verma", "role": "employee", "department": "Engineering"},
        "E105": {"name": "Aarav Mehta", "role": "employee", "department": "Engineering"},
        "E114": {"name": "Priya Nair", "role": "employee", "department": "Design"},
        "E119": {"name": "Aarav Gupta", "role": "employee", "department": "Sales"},
        "E101": {"name": "Ananya Sharma", "role": "hr", "department": "HR"},
        "E118": {"name": "Rohan Kulkarni", "role": "hr", "department": "HR"},
        "E103": {"name": "Vikram Nair", "role": "it_admin", "department": "Admin"},
        "E122": {"name": "Deepak Joshi", "role": "it_admin", "department": "Admin"},
    }
}


class DemoTokenRequest(BaseModel):
    """Demo persona selection payload."""

    company_id: str
    employee_id: str


class FollowUpRequest(BaseModel):
    """Payload for contextual follow-up chip suggestions."""

    query: str
    reply: str
    role: str = "employee"


def _persona_list() -> list[dict[str, str]]:
    personas = DEMO_PERSONAS.get(COMPANY_ID, {})
    return [
        {
            "employee_id": eid,
            "name": meta["name"],
            "role": meta["role"],
            "department": meta["department"],
        }
        for eid, meta in personas.items()
    ]


def _origin_from_url(url: str) -> str:
    parsed = urlparse(url)
    if parsed.scheme and parsed.netloc:
        return f"{parsed.scheme}://{parsed.netloc}"
    return url.rstrip("/")


def _render_portal_html(api_url: str, branding_registry: dict | None = None) -> str:
    safe_company = escape(COMPANY_NAME)
    branding = get_company_branding(COMPANY_ID, branding_registry)
    bootstrap_json = json.dumps(
        {
            "api_url": api_url.rstrip("/"),
            "company_id": COMPANY_ID,
            "company_name": COMPANY_NAME,
            "default_employee_id": DEFAULT_EMPLOYEE_ID,
            "personas": _persona_list(),
            "branding": branding.model_dump(),
        }
    ).replace("</", "<\\/")

    return f"""<!DOCTYPE html>
<html lang="en" data-theme="light">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>{safe_company} — HR &amp; IT Helpdesk Portal</title>
  <link rel="icon" type="image/svg+xml" href="/static/mascot.svg" />
  <link rel="stylesheet" href="/static/styles.css" />
</head>
<body>
  <a class="skip-link" href="#chatInput">Skip to chat</a>
  <div class="demo-ribbon" role="note">
    <span class="demo-pill">Demo login</span>
    <span>
      Synthetic {safe_company} workspace — short-lived JWTs stay strictly in JS memory
      and are disabled in production.
    </span>
  </div>

  <header class="topbar">
    <div class="topbar-inner">
      <div class="brand">
        <div id="brandMark" class="brand-mark"></div>
        <div class="brand-text">
          <span class="brand-name">{safe_company}</span>
          <span class="brand-sub">HR &amp; IT Helpdesk Portal · Meet Sam</span>
        </div>
      </div>

      <div class="topbar-actions">
        <div class="user-chip" aria-live="polite" aria-atomic="true">
          <span id="topbarAvatar" class="avatar-circle avatar-indigo">PV</span>
          <span id="topbarUserName">Loading...</span>
        </div>
        <button id="switchPersonaBtn" class="btn btn-sm" type="button">Switch Demo User</button>
        <button id="themeToggleBtn" class="btn btn-icon" type="button"
                aria-label="Switch to dark mode">☾</button>
      </div>
    </div>
  </header>

  <main class="page-shell">
    <section class="hero-card" aria-label="Welcome banner">
      <div class="hero-left">
        <div id="heroMascotStage" class="mascot-stage"></div>
        <div class="hero-copy">
          <h1 id="heroGreeting">Welcome back!</h1>
          <p>
            Ask Sam about policies, leave balances, or IT support tickets.
            All data is scoped strictly to your signed-in role.
          </p>
          <div class="hero-meta">
            <span id="heroRoleBadge" class="badge badge-role-employee">Employee</span>
            <span id="heroDeptBadge" class="badge badge-dept">Engineering</span>
          </div>
        </div>
      </div>
      <div id="heroSessionStatus" class="hero-status">Initializing session...</div>
    </section>

    <section id="workspaceGrid" class="workspace-grid single-col">
      <article class="card chat-card" aria-label="Helpdesk assistant chat">
        <div class="chat-header">
          <div class="chat-header-left">
            <div>
              <h2 class="chat-header-title">Ask Sam</h2>
              <p class="chat-header-sub">
                Grounded answers with policy citations &amp; live RBAC checks
              </p>
            </div>
          </div>
          <button id="clearChatBtn" class="btn btn-sm chat-clear-btn"
                  type="button">Clear chat</button>
        </div>

        <div id="chatSuggestions" class="chat-suggestions" aria-label="Suggested questions"></div>

        <div id="chatMessages" class="chat-messages" role="log"
             aria-live="polite" aria-busy="false"></div>

        <form id="chatForm" class="chat-form">
          <label class="sr-only" for="chatInput">Ask a question</label>
          <input id="chatInput" class="chat-input" type="text" maxlength="4000"
                 autocomplete="off"
                 aria-label="Ask Sam a question"
                 placeholder="Ask Sam a question..." />
          <button id="chatSendBtn" class="btn btn-primary" type="submit">Send</button>
        </form>
      </article>

      <aside id="rolePanelStack" class="role-panel-stack" hidden
             aria-label="Role dashboard panel"></aside>
    </section>

    <section class="quick-grid" aria-label="Quick overview">
      <article class="card">
        <div class="card-header">
          <h2 class="card-title">My Leave Balance</h2>
          <span class="card-sub">Current year</span>
        </div>
        <div id="leaveCardBody">
          <p class="empty-text">Loading leave balance...</p>
        </div>
      </article>

      <article class="card">
        <div class="card-header">
          <h2 class="card-title">My Open Tickets</h2>
          <span id="myTicketsCount" class="card-sub">—</span>
        </div>
        <div id="myTicketsBody">
          <p class="empty-text">Loading tickets...</p>
        </div>
      </article>

      <article class="card quick-grid-policies">
        <div class="card-header">
          <h2 class="card-title">Helpful Policies</h2>
          <span class="card-sub">Quick ask</span>
        </div>
        <div id="helpfulPoliciesBody">
          <p class="empty-text">Loading policy shortcuts...</p>
        </div>
      </article>
    </section>
  </main>

  <div id="loginModal" class="modal-backdrop" role="dialog" aria-modal="true"
       aria-labelledby="loginModalTitle" hidden>
    <div class="modal-card">
      <div class="modal-header">
        <div>
          <h2 id="loginModalTitle" class="modal-title">
            <span>{safe_company}</span>
            <span class="demo-pill">Demo login</span>
          </h2>
          <p class="modal-sub">Choose a synthetic persona to mint a short-lived in-memory JWT.</p>
        </div>
        <button id="closeModalBtn" class="btn btn-sm" type="button"
                aria-label="Close demo login dialog">Close</button>
      </div>
      <div id="personaGroups"></div>
    </div>
  </div>

  <script type="application/json" id="portal-config">{bootstrap_json}</script>
  <script src="/static/portal.js"></script>
</body>
</html>"""


def create_portal_app(
    *,
    api_url: str | None = None,
    company_secrets: dict[str, str] | None = None,
    jwt_issuer: str | None = None,
    jwt_audience: str | None = None,
    app_env: str | None = None,
) -> FastAPI:
    """Create the demo-only SAMY employee portal FastAPI app (disabled in production)."""
    resolved_api_url = (api_url or os.getenv("PORTAL_API_URL", "http://localhost:8000")).rstrip("/")
    resolved_env = (app_env if app_env is not None else settings.app_env).strip().lower()
    if resolved_env == "production":
        raise RuntimeError("Demo portal is disabled when APP_ENV=production.")

    resolved_secrets = (
        company_secrets if company_secrets is not None else settings.get_company_jwt_secrets()
    )
    if not resolved_secrets:
        raise RuntimeError("COMPANY_JWT_SECRETS must be configured to run the demo portal.")

    resolved_issuer = jwt_issuer or settings.jwt_issuer
    resolved_audience = jwt_audience or settings.jwt_audience
    api_origin = _origin_from_url(resolved_api_url)

    branding_registry = load_company_branding_registry(settings.company_branding_file)
    app = FastAPI(title=f"{COMPANY_NAME} Helpdesk Demo Portal", version="0.2.0")
    app.state.branding_registry = branding_registry

    @app.middleware("http")
    async def add_security_headers(request: Request, call_next):
        response = await call_next(request)
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; "
            f"script-src 'self' {api_origin}; "
            "style-src 'self'; "
            "img-src 'self' data:; "
            f"connect-src 'self' {api_origin}; "
            "frame-ancestors 'none'; "
            "base-uri 'self';"
        )
        response.headers["X-Content-Type-Options"] = "nosniff"
        return response

    @app.get("/", response_class=HTMLResponse)
    def index() -> HTMLResponse:
        return HTMLResponse(
            content=_render_portal_html(resolved_api_url, app.state.branding_registry)
        )

    @app.get("/static/styles.css")
    def portal_styles() -> FileResponse:
        return FileResponse(STATIC_DIR / "styles.css", media_type="text/css")

    @app.get("/static/portal.js")
    def portal_script() -> FileResponse:
        return FileResponse(STATIC_DIR / "portal.js", media_type="application/javascript")

    @app.get("/static/mascot.svg")
    def portal_mascot() -> FileResponse:
        return FileResponse(STATIC_DIR / "mascot.svg", media_type="image/svg+xml")

    @app.get("/api/demo-config")
    def get_demo_config() -> dict[str, Any]:
        return {
            "company_id": COMPANY_ID,
            "company_name": COMPANY_NAME,
            "api_url": resolved_api_url,
            "default_employee_id": DEFAULT_EMPLOYEE_ID,
            "personas": _persona_list(),
        }

    @app.get("/api/portal-content")
    def get_portal_content(
        role: str = Query(default="employee"),
    ) -> dict[str, Any]:
        clean_role = role.strip().lower()
        if clean_role not in WELCOME_MESSAGES:
            clean_role = "employee"
        return {
            "company_name": COMPANY_NAME,
            "mascot_name": MASCOT_NAME,
            "role": clean_role,
            "welcome_message": WELCOME_MESSAGES[clean_role],
            "suggestions": get_suggestions_for_role(clean_role),
            "helpful_policies": POLICY_LINKS,
            "empty_states": EMPTY_STATES,
            "error_messages": ERROR_MESSAGES,
            "status_labels": STATUS_LABELS,
            "a11y_labels": ACCESSIBILITY_LABELS,
        }

    @app.post("/api/follow-ups")
    def fetch_follow_ups(body: FollowUpRequest) -> dict[str, Any]:
        clean_role = body.role.strip().lower()
        if clean_role not in WELCOME_MESSAGES:
            clean_role = "employee"
        return {
            "follow_ups": get_follow_ups(body.query, body.reply, clean_role),
        }

    @app.post("/api/demo-token")
    def issue_demo_token(body: DemoTokenRequest) -> dict[str, Any]:
        if (app_env if app_env is not None else settings.app_env).strip().lower() == "production":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Demo login is disabled in production.",
            )
        cid = body.company_id.strip().lower()
        eid = body.employee_id.strip().upper()
        persona = DEMO_PERSONAS.get(cid, {}).get(eid)
        if persona is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Unknown demo company or employee persona.",
            )
        secret = resolved_secrets.get(cid)
        if not secret:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"No signing secret configured for company '{cid}'.",
            )

        token = mint_jwt_token(
            company_id=cid,
            employee_id=eid,
            role=persona["role"],
            secret=secret,
            issuer=resolved_issuer,
            audience=resolved_audience,
            expires_in_seconds=DEMO_TOKEN_TTL_SECONDS,
        )
        return {
            "token": token,
            "expires_in": DEMO_TOKEN_TTL_SECONDS,
            "company_id": cid,
            "employee_id": eid,
            "role": persona["role"],
            "label": f"{cid} | {eid} ({persona['name']}, {persona['role']})",
        }

    return app
