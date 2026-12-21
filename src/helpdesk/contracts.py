"""Shared contracts, data models, and protocols for the Helpdesk AI Agent.

All components (RAG, MCP Server, Guardrails, Agent Graph) adhere strictly
to these interfaces to ensure modularity and avoid merge conflicts.
"""

from __future__ import annotations

from enum import StrEnum
from typing import Any, Protocol, TypedDict

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# 1. Identity, Roles & Session Context
# ---------------------------------------------------------------------------
class UserRole(StrEnum):
    """User roles defining authorization scope in the helpdesk system."""

    EMPLOYEE = "employee"
    HR = "hr"
    IT_ADMIN = "it_admin"


class SessionContext(BaseModel):
    """Context identifying the active session tenant, user, and authorization role."""

    company_id: str = Field(
        description="Authenticated company/tenant ID (e.g., samy_web_technologies)"
    )
    employee_id: str = Field(description="Unique employee ID (e.g., E101)")
    role: UserRole = Field(default=UserRole.EMPLOYEE, description="Authorization role")
    metadata: dict[str, Any] = Field(
        default_factory=dict, description="Optional extra session metadata"
    )


# ---------------------------------------------------------------------------
# 2. RAG Contracts
# ---------------------------------------------------------------------------
class Chunk(BaseModel):
    """A retrieved or ingested document chunk with provenance metadata."""

    chunk_id: str = Field(description="Unique identifier for the chunk")
    source: str = Field(description="Document source name or file path")
    section: str = Field(description="Header or section name in the document")
    text: str = Field(description="Raw text content of the chunk")
    score: float = Field(default=0.0, description="Relevance similarity score (0.0 to 1.0)")
    metadata: dict[str, Any] = Field(
        default_factory=dict, description="Arbitrary additional chunk metadata"
    )


class Citation(BaseModel):
    """Provenance citation for an answer."""

    source: str = Field(description="Source document name")
    section: str = Field(description="Section heading or title")


class PolicyAnswer(BaseModel):
    """Synthesized response to an HR/IT policy question with cited sources."""

    answer: str = Field(description="Natural language answer or refusal")
    citations: list[Citation] = Field(
        default_factory=list, description="List of cited source files and sections"
    )
    confidence: float = Field(default=0.0, description="Confidence score")
    is_known: bool = Field(
        default=True, description="False if retrieval confidence was below threshold"
    )


class Retriever(Protocol):
    """Protocol for vector store / knowledge base retrieval."""

    def search(self, query: str, top_k: int = 3) -> list[Chunk]:
        """Search the knowledge base and return top_k most relevant chunks."""
        ...


# ---------------------------------------------------------------------------
# 3. MCP Tool Contracts (PostgreSQL / Relational Data)
# ---------------------------------------------------------------------------
class LeaveBalance(BaseModel):
    """Employee leave balance record."""

    company_id: str
    employee_id: str
    annual_leave: int
    sick_leave: int
    casual_leave: int
    updated_at: str


class EmployeeProfile(BaseModel):
    """Employee public and department profile."""

    company_id: str
    employee_id: str
    name: str
    email: str
    department: str
    role: str
    join_date: str


class ITTicket(BaseModel):
    """IT Support ticket record."""

    company_id: str
    ticket_id: str
    employee_id: str
    issue_type: str
    status: str
    priority: str
    description: str
    created_at: str


class GetLeaveBalanceInput(BaseModel):
    """Input parameters for leave balance retrieval with caller context."""

    employee_id: str = Field(
        pattern=r"^E\d{3,6}$",
        description="Target employee ID in format E followed by 3-6 digits (e.g., E102)",
    )
    requester_id: str = Field(
        pattern=r"^E\d{3,6}$",
        description="Calling session employee ID for server-side RBAC validation",
    )
    requester_role: str = Field(
        default="employee",
        description="Calling user authorization role: employee, hr, or it_admin",
    )


class GetEmployeeProfileInput(BaseModel):
    """Input parameters for employee profile retrieval with caller context."""

    employee_id: str = Field(
        pattern=r"^E\d{3,6}$",
        description="Target employee ID in format E followed by 3-6 digits (e.g., E102)",
    )
    requester_id: str = Field(
        pattern=r"^E\d{3,6}$",
        description="Calling session employee ID for server-side RBAC validation",
    )
    requester_role: str = Field(
        default="employee",
        description="Calling user authorization role: employee, hr, or it_admin",
    )


class ListOpenTicketsInput(BaseModel):
    """Input parameters for listing open IT tickets with caller context."""

    employee_id: str | None = Field(
        default=None,
        description="Optional employee ID to filter tickets for a specific user",
    )
    requester_id: str | None = Field(
        default=None,
        description="Calling session employee ID for server-side RBAC validation",
    )
    requester_role: str = Field(
        default="employee",
        description="Calling user authorization role: employee, hr, or it_admin",
    )


# ---------------------------------------------------------------------------
# 4. Guardrails Contracts
# ---------------------------------------------------------------------------
class VerdictStatus(StrEnum):
    """Verdict classification returned by input guardrails."""

    PASSED = "passed"
    BLOCKED_INJECTION = "blocked_injection"
    BLOCKED_SCOPE = "blocked_scope"
    BLOCKED_ACCESS = "blocked_access"


class GuardrailVerdict(BaseModel):
    """Outcome of guardrail analysis on user input."""

    status: VerdictStatus = Field(description="Pass or specific block category")
    reason: str = Field(default="", description="Human-readable reason for block")
    safe_text: str = Field(
        default="", description="Sanitized version of text or refusal message"
    )
    triggered_rules: list[str] = Field(
        default_factory=list, description="Names of rule(s) triggered"
    )


class Guardrail(Protocol):
    """Protocol for input filtering and output sanitization."""

    def check_input(self, text: str, session: SessionContext) -> GuardrailVerdict:
        """Inspect input text and user session; return verdict."""
        ...

    def sanitize_output(self, text: str, session: SessionContext) -> str:
        """Scrub PII and enforce data governance on output text."""
        ...


# ---------------------------------------------------------------------------
# 5. Agent State for LangGraph
# ---------------------------------------------------------------------------
class AgentState(TypedDict, total=False):
    """State dictionary passed through LangGraph nodes."""

    messages: list[Any]
    session: SessionContext
    route: str  # "policy" | "employee_data" | "out_of_scope" | "blocked"
    verdict: GuardrailVerdict | None
    retrieved_chunks: list[Chunk]
    tool_results: list[dict[str, Any]]
    final_response: str
