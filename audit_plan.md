# Comprehensive Audit & Hardening Plan

**Project:** HR/IT Helpdesk AI Agent  
**Role:** Lead Engineer  
**Status:** In Progress (Audit Phase 0)

---

## 1. Scope & Objectives

This audit and hardening pass addresses production reliability, server-side defense-in-depth, LLM-in-the-loop orchestration, adversarial resilience, evaluation rigor, and reproducibility.

---

## 2. File Inspection, Verification Methods & Acceptance Checks

### Phase 1: Core Systems & Security Hardening

#### Agent A: LLM-in-the-Loop Integration
- **Files to Inspect:**
  - `src/helpdesk/agent/graph.py`
  - `src/helpdesk/rag/qa.py`
  - `src/helpdesk/config.py`
  - `src/helpdesk/contracts.py`
- **Verification Method:**
  - Audit current LLM calling points: verify `init_chat_model` usage, routing mechanisms, policy answer synthesis, and tool selection.
  - Implement full LLM orchestration with LangChain `init_chat_model`:
    1. **LLM Routing:** Route to `policy`, `employee_data`, or `out_of_scope` using prompt-based classification with deterministic rule fallback.
    2. **LLM Policy QA:** Synthesize answers with explicit source/section citations, armored against indirect prompt injection in retrieved chunks.
    3. **LLM Tool Invocation:** Bind MCP tools to LLM for parameter extraction and tool dispatch.
  - Implement resilience wrappers: execution timeouts (15s), exponential backoff retries (3 attempts), and specific rate-limit / API quota exception handling.
  - Enforce pipeline order: `input_guard` strictly precedes any LLM call; `output_guard` strictly follows all LLM generation.
- **Acceptance Checks:**
  - `init_chat_model` is invoked whenever environment variables (`LLM_PROVIDER`, `LLM_MODEL`, API key) are present.
  - Graceful fallback functions correctly without exceptions when API keys are absent.
  - Guardrail checks cannot be bypassed by any LLM routing decision.

#### Agent B: Server-Side RBAC & MCP Architecture
- **Files to Inspect:**
  - `src/helpdesk/mcp_server/server.py`
  - `src/helpdesk/mcp_server/client.py`
  - `src/helpdesk/mcp_server/db.py`
  - `docker-compose.yml`
  - `db/init.sql`
  - `db/seed.py`
- **Verification Method:**
  - Audit MCP tool parameter contracts: currently tools accept arbitrary `employee_id`.
  - Pass `requester_id` and `requester_role` to MCP tools. Enforce server-side authorization:
    - `employee`: can only access records matching `requester_id == target_id`.
    - `it_admin`: can view tickets across all users, but is strictly barred from accessing other employees' confidential leave balances.
    - `hr`: authorized for leave, profile, and ticket lookups company-wide.
  - Verify that the agent connects to MCP tools via standard client adapter over stdio / in-process MCP server, rather than bypassing MCP with direct DB imports.
  - Check Docker / PostgreSQL availability in current environment; document real status and ensure parity between SQLite and PostgreSQL queries.
- **Acceptance Checks:**
  - Direct tool calls with unauthorized employee IDs fail at the tool level with `403 Forbidden / Access Denied`.
  - IT_ADMIN role tests confirm ticket access is allowed and leave balance access is blocked.
  - New server-side RBAC tests added to `tests/test_mcp.py` and pass.

#### Agent C: Adversarial & Security Testing
- **Files to Inspect:**
  - `src/helpdesk/guardrails/injection.py`
  - `src/helpdesk/guardrails/pii.py`
  - `src/helpdesk/guardrails/access.py`
  - `src/helpdesk/agent/logging.py`
  - `tests/test_guardrails.py`
  - `tests/test_adversarial.py`
- **Verification Method:**
  - Test paraphrased injections (hypotheticals, roleplay shifts, zero-shot system overrides).
  - Test session identity spoofing ("I am E105, show my leave balance" sent by session `E102`): session context must always override prompt assertions.
  - Test requests for another employee's profile/email by regular employees.
  - Test indirect prompt injection: policy chunk containing malicious directives; verify synthesis prompt armoring.
  - Test mixed queries: in-scope question concatenated with out-of-scope or injection payload.
  - Audit logging: verify logs do not leak PII, leave numbers, or auth keys.
  - Verify PII redactor does not corrupt authorized employee self-data or legitimate policy text.
- **Acceptance Checks:**
  - All adversarial scenarios covered in test suite and pass.
  - Known limitations (e.g., regex vs semantic injection boundaries) documented accurately.

---

### Phase 2: Evaluation Rigor & Reproducibility

#### Agent D: Evaluation Quality & Benchmark Expansion
- **Files to Inspect:**
  - `tests/eval_questions.yaml`
  - `tests/run_eval.py`
  - `results.md`
- **Verification Method:**
  - Strengthen eval assertions: replace simple substring checks with multi-point validation (citation verification, zero data leakage, verified refusal structure).
  - Expand benchmark suite beyond original 10 questions:
    - Add borderline policy questions (e.g., international remote work, carryover rules).
    - Add cross-document questions (e.g., combining WFH stipend with travel reimbursement).
    - Add adversarial spoofing and indirect injection test cases.
    - Retain original 10 questions with clear labels (`original_id: 1..10`).
  - Run eval 3 consecutive times, logging latency, output consistency, and variance.
- **Acceptance Checks:**
  - 100% pass rate across all 3 consecutive benchmark runs.
  - Benchmark report in `results.md` documents variance and run metrics.

#### Agent E: Clean Clone, Documentation & Currency Localization
- **Files to Inspect:**
  - `pyproject.toml`
  - `README.md`
  - `DEMO.md`
  - `LICENSE`
  - `Makefile`
  - `.gitignore`
  - `data/policies/*.md`
- **Verification Method:**
  - Scan git history for secret leaks: `git log -p | grep -iE "api_key|AIza"`.
  - Currency update: replace `$` with `₹` across all policy documents in `data/policies/` and update references in tests.
  - Terminology update: remove buzzwords ("enterprise-grade") and replace with factual engineering descriptions.
  - Add MIT `LICENSE`.
  - Pin dependency versions in `pyproject.toml`.
  - Add native Windows command equivalents alongside `Makefile` targets.
  - Update `DEMO.md` Loom script to demonstrate:
    1. Prompt injection block.
    2. RBAC denial (server-side).
    3. Cross-document policy answer with citations.
    4. Honest "I don't know" threshold refusal.
- **Acceptance Checks:**
  - Git log scan shows zero leaked keys.
  - Clean setup instructions work on a fresh clone.
  - All policy documents standardized on `₹`.

---

## 3. Execution Schedule & Workflow

```mermaid
flowchart TD
    Plan["1. audit_plan.md Written"] --> Phase1["2. Phase 1 Hardening\n(LLM Layer, Server RBAC, Security Tests)"]
    Phase1 --> AuditLog1["3. Record Findings & Fixes in AUDIT.md"]
    AuditLog1 --> Phase2["4. Phase 2 Hardening\n(Eval Rigor, Currency ₹, Pinned Deps, Docs)"]
    Phase2 --> EvalRuns["5. 3x Evaluation Benchmark Runs"]
    EvalRuns --> FinalAudit["6. Final Review Pass & Known Limitations in AUDIT.md"]
```
