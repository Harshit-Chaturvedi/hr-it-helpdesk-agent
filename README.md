# SAMY WEB TECHNOLOGIES — HR & IT Helpdesk AI Agent

A multi-tenant HR and IT Helpdesk AI agent built with **LangGraph**, **FastMCP**, **ChromaDB**, **PostgreSQL**, and **FastAPI**, showcased with a single-company demo for **SAMY WEB TECHNOLOGIES** (`samy_web_technologies`). It answers company policy questions with citations, queries employee leave balances and IT tickets over MCP with server-side RBAC, blocks prompt injections, redacts PII, and embeds via a single `<script>` tag.

> The multi-company architecture, per-company JWT signing secrets, DB scoping, and isolation tests remain intact. Only the demo seed data and demo portal target the fictional company **SAMY WEB TECHNOLOGIES** (all people, emails, and policies are synthetic).

---

## Key Capabilities

- **Multi-Company Architecture, Single-Company Demo:** Every database query, MCP tool call, Chroma collection (`policies_<company_id>`), policy upload, rate limit, usage counter, and audit log is scoped by `company_id` from a verified HS256 JWT.
- **10 Consistent Policy Docs + Citations:** Indexes `.md` and `.txt` policies under `data/policies/samy_web_technologies/` with source/section citation chips and an `"I don't know"` fallback below similarity threshold.
- **MCP Tool Calling + Server-Side RBAC:** LangGraph LLM tool binding (`get_leave_balance`, `get_employee_profile`, `list_open_tickets`) over FastMCP stdio, where `company_id`, `requester_id`, and `requester_role` are injected from the verified session and hidden from the model's tool schema.
- **Dashboard & Original Mascot ("Sam"):** Midnight indigo / coral-amber / teal design system with light & dark mode, `prefers-reduced-motion` support, inline SVG mascot (`greeting`, `thinking`, `happy`, `confused`, `error`), role-grouped **Demo login** (disabled when `APP_ENV=production`), quick cards, role-aware panels (HR Team Overview + Policy Upload; IT Admin Ticket Queue), clickable role-based chips with dynamic follow-ups, and a Copy button on every bot reply.
- **Security Controls:** In-memory JWT only (no `localStorage`/`sessionStorage` tokens), signing secrets kept server-side, DOM-only safe rendering (zero `innerHTML`), strict CSP (`default-src 'self'`, no `'unsafe-inline'`), strict per-company CORS (no `*` wildcard), least-privilege DB roles (`helpdesk_reader`, `helpdesk_deleter`), and privacy-safe audit logs (`logs/audit.jsonl`).
- **Refused-Question Privacy Note:** Refused policy questions are logged per company without user identity (emails, employee IDs, and 8+ digit phone runs masked; truncated to 300 chars), may still contain names typed by the user, are visible to that company's HR only, and are deleted with the company.

---

## Architecture

```mermaid
flowchart LR
    U[Portal / Widget] --> IG[input_guard]
    IG -->|blocked| REF[Refusal]
    IG -->|passed| RT[LLM Router]
    RT -->|policy| RAG[ChromaDB + LLM Answer]
    RT -->|employee_data| MCP[LLM Tool Binding -> FastMCP -> Postgres/SQLite]
    RT -->|out_of_scope| REF
    RT -->|router_error| ERR[Try Again Message]
    RAG --> OG[output_guard]
    MCP --> OG
    REF --> OG
    ERR --> OG
    OG --> RES[Response]
```

---

## Quick Start (One Command with Docker)

1. **Clone and configure `.env`:**
   ```bash
   git clone https://github.com/Harshit-Chaturvedi/hr-it-helpdesk-agent.git
   cd hr-it-helpdesk-agent
   cp .env.example .env
   ```
   Set your LLM key (`GROQ_API_KEY` or `GEMINI_API_KEY`), Postgres passwords (`POSTGRES_PASSWORD`, `POSTGRES_READER_PASSWORD`, `POSTGRES_DELETER_PASSWORD`), and `COMPANY_JWT_SECRETS` (>=32 bytes) / `COMPANY_ALLOWED_ORIGINS` for `samy_web_technologies`.

2. **Start PostgreSQL, API, and Demo Portal together:**
   ```bash
   docker compose up -d --build
   ```
   - Helpdesk API: `http://127.0.0.1:8000`
   - Demo Employee Portal: `http://127.0.0.1:8001` (automatically disabled when `APP_ENV=production`)
   - PostgreSQL: `127.0.0.1:5432`

### Local Python Setup (Development & Tests)

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
python -m db.seed
python -m src.helpdesk.rag.ingest
pytest -m "not live and not postgres" -v
```

---

## Demo Walkthrough

Open `http://localhost:8001` after `docker compose up -d --build` (see [DEMO.md](DEMO.md) for the full 2-minute script and policy fact table):

- **Employees (default `E102` Priya Verma):** View own leave balance & open tickets, ask policy questions (`₹30,000` stipend, `20` annual leave days), denied colleague lookup (`E105`).
- **HR (`E101` Ananya Sharma, `E118` Rohan Kulkarni):** Team Overview panel (30 employees, department breakdown, low-leave employees), Policy Upload (`.md`/`.txt`), shared-name disambiguation (`Priya` -> `E102` / `E114`).
- **IT Admin (`E103` Vikram Nair, `E122` Deepak Joshi):** Ticket Queue panel (`OPEN`, `IN_PROGRESS`, `RESOLVED`, `CLOSED` counts across 25 tickets).

### Screenshots

Screenshots from the real-browser desktop and mobile checks are saved under `docs/assets/screenshots/`:
- `samy_employee_desktop.png`
- `samy_hr_desktop.png`
- `samy_it_admin_desktop.png`
- `samy_employee_mobile.png`

---

## Embedding the Chat Widget

Add one `<script>` tag to your intranet page and configure `COMPANY_ALLOWED_ORIGINS` in `.env`:

```html
<script
  src="https://helpdesk.example.com/widget.js"
  data-api-url="https://helpdesk.example.com"
  data-token-url="/api/helpdesk-token"
  data-title="HR & IT Helpdesk">
</script>
```

- Your backend `/api/helpdesk-token` endpoint authenticates the user and mints a short-lived HS256 JWT (`exp - iat <= 3600` seconds) signed with that company's secret.
- Signing secrets never reach the browser; tokens live only in JS memory and renew automatically on `401` without clearing chat history.

---

## API & Helper Endpoints

| Endpoint | Auth / Role | Purpose |
| --- | --- | --- |
| `GET /health` | Public | Liveness check (`{"status": "ok"}`) |
| `GET /widget.js` | Public | Embeddable chat widget script with inline SVG mascot "Sam" |
| `POST /chat` | Valid JWT | Authenticated helpdesk query |
| `GET /me/summary` | DB-verified caller | Caller's own profile, leave balance, and open tickets (JWT identity only) |
| `GET /hr/team-overview` | DB-verified `hr` | Company-scoped employee count, departments, low-leave list, roster |
| `GET /it/ticket-queue` | DB-verified `it_admin` or `hr` | Company-scoped ticket status summary and active ticket list |
| `POST /policies/upload` | DB-verified `hr` | Upload `.md`/`.txt` policy (<=1 MiB) and atomically re-index |
| `GET /usage` | DB-verified `hr` | Per-company and per-user request counts |
| `GET /audit-logs` | DB-verified `hr` | Privacy-safe audit events for the caller's company |
| `DELETE /employees/{id}` | DB-verified `hr` | Delete one employee's records in the caller's company |

Operator-only full company deletion (requires interactive `company_id` confirmation):

### Per-Company Branding (`COMPANY_BRANDING_FILE`)

Set `COMPANY_BRANDING_FILE` to a JSON file keyed by `company_id` (if unset, only the built-in `samy_web_technologies` demo branding is loaded; unknown companies receive a neutral generic branding):

```json
{
  "alpha_corp": {
    "company_name": "Alpha Corp",
    "assistant_name": "Alex",
    "accent_color": "#0f172a",
    "highlight_color": "#0d9488",
    "logo_url": "/static/brands/alpha_corp/logo.svg",
    "logo_initial": "A",
    "greeting": "Hi! Ask Alex about Alpha Corp HR or IT policies.",
    "suggested_questions": ["What is the leave policy?"]
  }
}
```
```bash
python -m src.helpdesk.ops.delete_company --company <company_id>
```

---

## Testing

```powershell
# Lint
ruff check .

# Fast offline unit + API + security + SAMY demo tests
pytest -m "not live and not postgres" -v

# Live PostgreSQL integration tests (requires TEST_DATABASE_URL)
pytest tests/test_postgres_live.py -v

# Live LLM tests and eval (requires LLM API key in .env)
pytest -m live -v
python -m tests.run_eval --runs 3
```

---

## Known Limits

- **Rate limits & usage counters are in-memory:** They reset on API container restart; multi-replica deployments would require a shared Redis/Postgres store.
- **Regex + LLM guardrails:** Heuristic prompt-injection rules and the LLM router reduce risk, but novel paraphrased injections remain probabilistic rather than formally guaranteed.
- **Single-server ChromaDB persistence:** Vectors are stored on local disk (`chroma_data` volume), assuming a single API writer instance.

---

## License

[MIT](LICENSE) — Built by Harshit Chaturvedi.
