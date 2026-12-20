"""Plain, friendly microcopy constants for SAMY WEB TECHNOLOGIES and Sam."""

from __future__ import annotations

COMPANY_NAME = "SAMY WEB TECHNOLOGIES"
MASCOT_NAME = "Sam"

WELCOME_MESSAGES: dict[str, str] = {
    "employee": (
        "Hi, I am Sam, your helpdesk assistant at SAMY WEB TECHNOLOGIES. "
        "Ask about company policies, your leave balance, or IT support."
    ),
    "hr": (
        "Hi, I am Sam. You are signed in with HR access at SAMY WEB TECHNOLOGIES. "
        "Look up employee leave balances, review policies, or upload updated policy docs."
    ),
    "it_admin": (
        "Hi, I am Sam. You are signed in with IT Admin access at SAMY WEB TECHNOLOGIES. "
        "Check open tickets, review SLAs, or search IT and security policies."
    ),
}

EMPTY_STATES: dict[str, str] = {
    "no_open_tickets": "No open IT tickets right now. Everything is clear.",
    "no_low_leave_alerts": "No low-leave alerts to review.",
    "empty_chat": "Start a conversation by picking a prompt below or typing your question.",
    "no_audit_events": "No audit events recorded yet.",
}

ERROR_MESSAGES: dict[str, str] = {
    "network": "Could not reach the helpdesk service. Check your connection and try again.",
    "timeout": "That request took too long to finish. Please try again in a moment.",
    "rate_limit": "Too many requests in a short time. Wait a few seconds and send it again.",
    "unauthorized": "Your session has expired. Please sign in again to continue.",
    "forbidden": "You do not have permission to view that information.",
    "server_error": "Something went wrong on our side. Please try again shortly.",
    "upload_failed": "Could not upload that policy file. Check that it is .md or .txt under 1 MB.",
}

STATUS_LABELS: dict[str, str] = {
    "thinking": "Sam is checking...",
    "ready": "Ready",
    "copied": "Copied",
    "demo_badge": "Demo Mode",
    "theme_light": "Light mode",
    "theme_dark": "Dark mode",
}

POLICY_LINKS: list[dict[str, str]] = [
    {
        "title": "Leave & Time Off",
        "filename": "leave_policy.md",
        "prompt": "Summarize the annual, sick, and casual leave policy.",
    },
    {
        "title": "Remote & Hybrid Work",
        "filename": "remote_hybrid_work_policy.md",
        "prompt": "What is the work from home and hybrid policy?",
    },
    {
        "title": "Home Office Stipend",
        "filename": "home_office_stipend_policy.md",
        "prompt": "What is the home office setup stipend?",
    },
    {
        "title": "Expenses & Reimbursements",
        "filename": "expense_reimbursement_policy.md",
        "prompt": "What is the deadline for submitting expense reimbursements?",
    },
    {
        "title": "IT, VPN & Passwords",
        "filename": "password_access_policy.md",
        "prompt": "What are our password, MFA, and account lockout rules?",
    },
    {
        "title": "Code of Conduct",
        "filename": "code_of_conduct_policy.md",
        "prompt": "What is the code of conduct rule on accepting gifts from vendors?",
    },
]

ACCESSIBILITY_LABELS: dict[str, str] = {
    "launcher": "Open Sam helpdesk chat",
    "close": "Close Sam helpdesk chat",
    "copy": "Copy message",
    "send": "Send message",
    "theme_toggle": "Toggle light and dark theme",
    "role_picker": "Switch demo role",
    "policy_upload": "Upload a policy document",
}
