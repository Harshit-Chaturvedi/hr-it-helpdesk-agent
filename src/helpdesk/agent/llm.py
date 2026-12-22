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


def check_and_raise_auth_error(exc: Exception) -> None:
    """Detect authentication and credential failures and fail fast with ValueError."""
    err_str = str(exc).lower()
    if any(
        k in err_str
        for k in (
            "401",
            "invalid api key",
            "invalid_api_key",
            "unauthorized",
            "api_key_invalid",
            "incorrect api key",
            "authentication_error",
        )
    ):
        raise ValueError(
            f"Authentication failed for configured LLM provider (invalid API key): {exc}"
        ) from exc


def extract_content_text(content: Any) -> str:
    """Extract string text safely from LLM message content (handles str, list of dicts, etc.)."""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for item in content:
            if isinstance(item, str):
                parts.append(item)
            elif isinstance(item, dict) and "text" in item:
                parts.append(item["text"])
            elif hasattr(item, "text"):
                parts.append(str(item.text))
            else:
                parts.append(str(item))
        return "".join(parts)
    return str(content)


def init_llm(timeout: float = 20.0) -> Any | None:
    """Initialize LangChain chat model exclusively from environment variables."""
    provider = settings.llm_provider.lower().strip()
    if provider in ("none", "offline", "deterministic", "disabled"):
        logger.info("Deterministic fallback mode active (LLM_PROVIDER=%s).", settings.llm_provider)
        return None

    api_key = settings.get_active_api_key()
    if not api_key:
        raise ValueError(
            f"Missing API key for configured LLM provider '{settings.llm_provider}'. "
            f"Please set the required environment variable in .env "
            f"(e.g. GEMINI_API_KEY or GROQ_API_KEY) or set LLM_PROVIDER=none."
        )

    try:
        from langchain.chat_models import init_chat_model

        model_provider = "google_genai" if provider in ("gemini", "google_genai") else provider

        if model_provider == "google_genai":
            import os

            os.environ["GOOGLE_API_KEY"] = api_key
            os.environ["GEMINI_API_KEY"] = api_key

        model = init_chat_model(
            model=settings.llm_model,
            model_provider=model_provider,
            api_key=api_key,
            temperature=0.0,
            timeout=timeout,
        )
        logger.info(
            "Startup: Active LLM provider '%s' with model '%s'",
            settings.llm_provider,
            settings.llm_model,
        )
        return model
    except Exception as exc:
        raise RuntimeError(
            f"Failed to initialize LLM provider '{settings.llm_provider}' "
            f"with model '{settings.llm_model}': {exc}"
        ) from exc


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
        status_code = getattr(exc, "status_code", None)
        if status_code is None:
            response = getattr(exc, "response", None)
            status_code = getattr(response, "status_code", None)
        cls_name = type(exc).__name__.lower()
        err_msg = str(exc).lower()
        if (
            status_code == 429
            or "ratelimiterror" in cls_name
            or "rate limit" in err_msg
            or "rate_limit_exceeded" in err_msg
            or "quota" in err_msg
        ):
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
            raw_text = extract_content_text(
                res.content if hasattr(res, "content") else res
            ).strip().lower()

            for category in ("employee_data", "policy", "out_of_scope"):
                if category in raw_text:
                    return category
            logger.warning("LLM routing returned unexpected label; returning router_error.")
            return "router_error"
        except Exception as exc:
            check_and_raise_auth_error(exc)
            logger.warning("LLM routing failed (%s); returning router_error.", type(exc).__name__)
            return "router_error"

    # Deterministic rule-based fallback
    lower = query.lower()
    has_id_match = bool(re.search(r"\bE\d{3,6}\b", lower, re.IGNORECASE))
    has_emp_kw = any(kw in lower for kw in RULE_BASED_EMPLOYEE_KEYWORDS)

    if has_emp_kw or (
        has_id_match and any(w in lower for w in ("leave", "ticket", "profile", "balance"))
    ):
        return "employee_data"

    return "policy"
