"""LLM-in-the-loop orchestration layer with retries, timeouts, and fallbacks."""

from __future__ import annotations

import re
from typing import Any

from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from src.helpdesk.agent.logging import logger
from src.helpdesk.config import settings
from src.helpdesk.contracts import SessionContext

RATE_LIMIT_NOTICE = (
    "Service Notice: AI model rate limit encountered. "
    "Please wait a few moments before submitting another request."
)

RULE_BASED_EMPLOYEE_KEYWORDS = [
    "leave balance", "leave days", "my leave", "annual leave balance",
    "sick leave balance", "casual leave balance", "days off left",
    "open tickets", "my tickets", "it ticket", "support ticket",
    "employee profile", "profile for", "who is", "staff directory",
]


def init_llm(timeout: float = 15.0) -> Any | None:
    """Initialize LangChain chat model exclusively from environment variables."""
    api_key = settings.get_active_api_key()
    if not api_key:
        return None

    try:
        from langchain.chat_models import init_chat_model

        return init_chat_model(
            model=settings.llm_model,
            model_provider=settings.llm_provider,
            api_key=api_key,
            temperature=0.0,
            timeout=timeout,
        )
    except Exception as exc:
        logger.warning("Failed to initialize LLM (%s); continuing in fallback mode.", exc)
        return None


@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=1, max=4),
    retry=retry_if_exception_type((TimeoutError, ConnectionError)),
    reraise=True,
)
def invoke_with_retry(llm: Any, messages: list[Any]) -> Any:
    """Invoke LLM with timeout, exponential backoff retries, and rate limit handling."""
    try:
        return llm.invoke(messages)
    except Exception as exc:
        err_msg = str(exc).lower()
        if "rate limit" in err_msg or "429" in err_msg or "quota" in err_msg:
            logger.error("LLM Rate limit reached: %s", exc)
            raise RuntimeError(RATE_LIMIT_NOTICE) from exc
        raise


def llm_route_query(
    query: str,
    session: SessionContext,
    llm: Any | None = None,
) -> str:
    """Classify user query into policy, employee_data, or out_of_scope via LLM."""
    if llm is not None:
        try:
            from langchain_core.messages import HumanMessage, SystemMessage

            sys_prompt = (
                "You are an enterprise HR/IT routing engine. Classify the user's intent into "
                "exactly ONE category:\n"
                "- 'policy': general company rules, benefits, leave, expenses, IT security.\n"
                "- 'employee_data': specific balance inquiry, active tickets, or profile.\n"
                "- 'out_of_scope': general trivia, coding, recipes, or non-work questions.\n"
                "Respond strictly with the single category label: "
                "policy, employee_data, or out_of_scope."
            )
            user_prompt = (
                f"User Query: {query}\n"
                f"Requester ID: {session.employee_id} (Role: {session.role.value})"
            )
            res = invoke_with_retry(
                llm, [SystemMessage(content=sys_prompt), HumanMessage(content=user_prompt)]
            )
            raw_text = (
                res.content if hasattr(res, "content") else str(res)
            ).strip().lower()

            for category in ("employee_data", "policy", "out_of_scope"):
                if category in raw_text:
                    return category
        except Exception as exc:
            logger.warning("LLM routing failed (%s); reverting to rule-based triage.", exc)

    # Deterministic rule-based fallback
    lower = query.lower()
    has_id_match = bool(re.search(r"\bE\d{3,6}\b", lower, re.IGNORECASE))
    has_emp_kw = any(kw in lower for kw in RULE_BASED_EMPLOYEE_KEYWORDS)

    if has_emp_kw or (
        has_id_match and any(w in lower for w in ("leave", "ticket", "profile", "balance"))
    ):
        return "employee_data"

    return "policy"
