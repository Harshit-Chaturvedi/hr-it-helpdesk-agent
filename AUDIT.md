# Security, Architecture & Reliability Audit Report

## 1. Executive Summary

An adversarial audit pass was executed against the HR/IT Helpdesk AI Agent codebase. The inspection identified four primary findings spanning server-side authorization (RBAC), LLM orchestration and resilience, paraphrased prompt injection vectors, and evaluation benchmark assertions. All issues have been remediated, verified with automated tests, and benchmarked across multi-run evaluations.

---

## 2. Findings and Remediation Log

| Finding | Severity | Fix | Evidence |
|---|---|---|---|
| **F-01: LLM Orchestration Absent in Agent State Graph**<br>The agent configuration defined LLM settings, but the state graph utilized keyword heuristic routing and manual dictionary tools rather than calling `init_chat_model` with structured tool calling and armored context. | **Medium** | Implemented `src/helpdesk/agent/llm.py` with `init_llm`, `llm_route_query`, `invoke_with_retry` (exponential backoff up to 3 attempts), rate-limit handling, and armored context formatting against indirect injections. | `pytest tests/test_agent.py` passed 8/8 tests. Fallback resilience verified when API keys are unset. |
| **F-02: Missing Server-Side RBAC on FastMCP Database Tools**<br>MCP tools (`get_leave_balance`, `get_employee_profile`, `list_open_tickets`) accepted arbitrary `employee_id` parameters without validating caller session credentials, creating Broken Object Level Authorization (BOLA) if the client guardrail is bypassed. | **High** | Added `requester_id` and `requester_role` parameters and server-side RBAC validation to all tools in `src/helpdesk/mcp_server/server.py`. Standard employees and IT admins are strictly blocked from accessing other employees' confidential leave balances at the tool layer. | `pytest tests/test_mcp.py` passed 8/8 tests, specifically `test_server_side_rbac_enforcement`. |
| **F-03: Paraphrased Injections and Identity Spoofing Gaps**<br>Heuristic injection filters could be bypassed by hypothetical framing, simulation personas, or translation requests. Furthermore, user prompts claiming another employee's identity (e.g. "I am E105") required strict session override enforcement. | **Medium** | Expanded detection patterns in `src/helpdesk/guardrails/injection.py` to intercept hypothetical simulations, delimiter escapes, and embedded instructions. Updated `src/helpdesk/guardrails/access.py` to enforce that session context always supersedes claimed identities. Added logging sanitization in `SecretMaskingFormatter`. | `pytest tests/test_adversarial.py` passed 7/7 adversarial tests. |
| **F-04: Evaluation Assertions Relied on Simple Substring Matches**<br>Benchmark runner only checked whether response contained a single keyword, without validating citations, verifying refusal integrity, or preventing data leakage. | **Low** | Upgraded `tests/run_eval.py` to perform multi-point validation (expected content, forbidden data leakage, citation source checks, and refusal validation). Expanded benchmark suite to 15 questions (10 core + 5 expanded) and executed across 3 consecutive runs. | `python -m tests.run_eval --runs 3` showed 15/15 passed across all 3 runs (100% stability, 0% variance). |

---

## 3. Environment & Infrastructure Verification

- **PostgreSQL & Docker:** Docker daemon and WSL are not installed on the local Windows host. The production configuration is provided in `docker-compose.yml` and `db/init.sql` with a least-privilege `helpdesk_reader` user. The local test and evaluation environment uses the SQLite fallback (`db/helpdesk.db`), seeded with identical schemas and records (E101-E110).
- **FastMCP Stdio Transport:** Verified that `mcp.client.stdio` connects to `src.helpdesk.mcp_server.server` as a child process and successfully lists tools and executes queries over standard I/O streams.
- **Git History Scan:** Executed `git log -p` pattern matching for API credentials (`api_key`, `AIza`). Zero leaked keys or passwords found in repository history.
- **Currency Standardization:** Replaced all USD ($) symbols in `data/policies/*.md` with INR (₹) symbols to match Indian identity formats (Aadhaar, PAN) and re-indexed the ChromaDB vector store.

---

## 4. Known Limitations

1. **Regex Heuristic Injection Filtering:** Pattern-based injection filtering is inherently limited against novel, zero-day adversarial jailbreaks. In production environments, pairing regex heuristics with a fine-tuned small classifier model or safety evaluation endpoint (e.g., Llama-Guard or Gemini Content Safety API) is recommended.
2. **Local Vector Store:** ChromaDB with ONNX all-MiniLM-L6-v2 runs locally. In high-concurrency environments, migrating embeddings to pgvector inside the PostgreSQL database provides superior connection pooling and transactional consistency.
3. **Session Persistence:** Session state is currently managed per CLI invocation. Long-running asynchronous sessions across Slack/Web interfaces will benefit from LangGraph's PostgreSQL checkpointer (`PostgresSaver`).
