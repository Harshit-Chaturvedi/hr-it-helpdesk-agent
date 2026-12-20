"""Role-aware starter prompts and deterministic follow-up suggestions."""

from __future__ import annotations

ROLE_SUGGESTIONS: dict[str, list[dict[str, str]]] = {
    "employee": [
        {
            "label": "My leave balance",
            "query": "How many annual leave days do I have left?",
        },
        {
            "label": "WFH & hybrid policy",
            "query": "What is the work from home and hybrid policy?",
        },
        {
            "label": "Home office stipend",
            "query": "What is the home office setup stipend?",
        },
        {
            "label": "VPN not connecting",
            "query": "My VPN is not connecting. What should I try first?",
        },
        {
            "label": "Password lockout rules",
            "query": "How many failed attempts lock my account, and how do I unlock it?",
        },
        {
            "label": "Expense deadlines",
            "query": "What is the deadline for submitting expense reimbursements?",
        },
    ],
    "hr": [
        {
            "label": "Lookup E105 leave",
            "query": "How many leave days does E105 have left?",
        },
        {
            "label": "Disambiguate Priya",
            "query": "What is Priya's leave balance?",
        },
        {
            "label": "Parental leave policy",
            "query": "What are the maternity and paternity leave entitlements?",
        },
        {
            "label": "Onboarding timeline",
            "query": "What is the onboarding checklist and timeline for a new hire?",
        },
        {
            "label": "Gifts & code of conduct",
            "query": "What is the code of conduct rule on accepting gifts from vendors?",
        },
        {
            "label": "Upload a new policy",
            "query": "How do I upload a new policy document so Sam can answer from it?",
        },
    ],
    "it_admin": [
        {
            "label": "Open IT tickets",
            "query": "Show all open IT support tickets.",
        },
        {
            "label": "High-priority tickets",
            "query": "List all high-priority or urgent IT tickets.",
        },
        {
            "label": "VPN troubleshooting",
            "query": "What are the standard VPN troubleshooting steps in our IT policy?",
        },
        {
            "label": "Lost laptop & encryption",
            "query": "What is the device encryption and lost laptop reporting policy?",
        },
        {
            "label": "Password & MFA rules",
            "query": "What are our password complexity and MFA requirements?",
        },
        {
            "label": "Ticket SLA times",
            "query": "What are the SLA response times for low, medium, and high-priority tickets?",
        },
    ],
}

FOLLOW_UP_SUGGESTIONS: dict[str, list[dict[str, str]]] = {
    "leave": [
        {
            "label": "Leave carry-forward",
            "query": "How many unused annual leave days carry forward to next year?",
        },
        {
            "label": "Sick leave proof",
            "query": "When is a medical certificate required for sick leave?",
        },
        {
            "label": "Upcoming holidays",
            "query": "What are the upcoming company holidays?",
        },
    ],
    "remote_work": [
        {
            "label": "Home office stipend",
            "query": "What is the home office setup stipend?",
        },
        {
            "label": "Internet allowance",
            "query": "Is there a monthly internet reimbursement for remote work?",
        },
        {
            "label": "Core working hours",
            "query": "What are the core hours when remote employees should be online?",
        },
    ],
    "stipend": [
        {
            "label": "How to claim expenses",
            "query": "How do I submit an expense claim for reimbursement?",
        },
        {
            "label": "WFH & hybrid policy",
            "query": "What is the work from home and hybrid policy?",
        },
        {
            "label": "Eligible equipment",
            "query": "Which items are eligible under the home office setup stipend?",
        },
    ],
    "expense": [
        {
            "label": "Receipt requirements",
            "query": "Do I need itemized receipts for every expense claim?",
        },
        {
            "label": "Approval timeline",
            "query": "How long does it take to reimburse an approved expense?",
        },
        {
            "label": "Home office stipend",
            "query": "What is the home office setup stipend?",
        },
    ],
    "password": [
        {
            "label": "MFA requirements",
            "query": "What are our multi-factor authentication requirements?",
        },
        {
            "label": "VPN access help",
            "query": "My VPN is not connecting. What should I try first?",
        },
        {
            "label": "Raise an IT ticket",
            "query": "How do I raise an IT ticket if my account stays locked?",
        },
    ],
    "security": [
        {
            "label": "Report a lost device",
            "query": "Who should I contact immediately if a company laptop is lost or stolen?",
        },
        {
            "label": "Device encryption rule",
            "query": "Is full-disk encryption required on all company laptops?",
        },
        {
            "label": "Phishing reporting",
            "query": "How do I report a suspicious email or phishing attempt?",
        },
    ],
    "tickets": [
        {
            "label": "High-priority tickets",
            "query": "List all high-priority or urgent IT tickets.",
        },
        {
            "label": "Ticket SLA times",
            "query": "What are the SLA response times for low, medium, and high-priority tickets?",
        },
        {
            "label": "Check ticket status",
            "query": "How can I check the status of my open IT tickets?",
        },
    ],
    "onboarding": [
        {
            "label": "First-week IT setup",
            "query": "What IT access and equipment do new hires receive in week one?",
        },
        {
            "label": "Probation leave rules",
            "query": "Can new hires take annual leave during probation?",
        },
        {
            "label": "Code of conduct",
            "query": "What are the key rules in the employee code of conduct?",
        },
    ],
    "holidays": [
        {
            "label": "My leave balance",
            "query": "How many annual leave days do I have left?",
        },
        {
            "label": "Optional holidays",
            "query": "How many optional or floating holidays do we get each year?",
        },
        {
            "label": "Year-end shutdown",
            "query": "Are there any company-wide year-end shutdown dates?",
        },
    ],
    "fallback": [
        {
            "label": "My leave balance",
            "query": "How many annual leave days do I have left?",
        },
        {
            "label": "Home office stipend",
            "query": "What is the home office setup stipend?",
        },
        {
            "label": "Open IT tickets",
            "query": "Show my open IT support tickets.",
        },
    ],
}

_TOPIC_KEYWORDS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("tickets", ("ticket", "sla", "incident", "escalation", "outage", "it support")),
    ("security", ("encrypt", "lost laptop", "stolen", "phishing", "breach", "security", "gift")),
    ("password", ("password", "lockout", "locked", "mfa", "2fa", "vpn", "reset", "login")),
    ("stipend", ("stipend", "home office", "desk", "monitor", "ergonomic", "allowance")),
    ("expense", ("expense", "reimburse", "receipt", "claim", "invoice", "per diem")),
    ("onboarding", ("onboard", "new hire", "probation", "orientation", "first week", "joining")),
    ("holidays", ("holiday", "public holiday", "floating", "festival", "shutdown")),
    ("remote_work", ("wfh", "work from home", "hybrid", "remote", "in-office", "office days")),
    ("leave", ("leave", "pto", "vacation", "sick", "casual", "maternity", "paternity", "parental")),
)


def _copy_chips(chips: list[dict[str, str]]) -> list[dict[str, str]]:
    return [{"label": chip["label"], "query": chip["query"]} for chip in chips]


def get_suggestions_for_role(role: str) -> list[dict[str, str]]:
    """Return starter prompt chips tailored to the given user role."""
    normalized = role.strip().lower() if role else ""
    chips = ROLE_SUGGESTIONS.get(normalized, ROLE_SUGGESTIONS["employee"])
    return _copy_chips(chips)


def get_follow_ups(query: str, reply: str, role: str) -> list[dict[str, str]]:
    """Return 2 to 3 relevant follow-up chips based on keyword matching."""
    combined = f"{query} {reply}".lower()
    normalized_query = query.strip().lower()
    normalized_role = role.strip().lower() if role else "employee"

    matched_topics = [
        topic
        for topic, keywords in _TOPIC_KEYWORDS
        if any(keyword in combined for keyword in keywords)
    ]

    if not matched_topics:
        matched_topics = ["fallback"]

    candidates: list[dict[str, str]] = []
    seen_queries: set[str] = {normalized_query}

    for topic in matched_topics:
        for chip in FOLLOW_UP_SUGGESTIONS[topic]:
            chip_key = chip["query"].strip().lower()
            if chip_key in seen_queries:
                continue
            seen_queries.add(chip_key)
            candidates.append({"label": chip["label"], "query": chip["query"]})
            if len(candidates) == 3:
                return candidates

    if normalized_role == "hr" and len(candidates) < 2:
        hr_extra = {
            "label": "Lookup E105 leave",
            "query": "How many leave days does E105 have left?",
        }
        if hr_extra["query"].lower() not in seen_queries:
            candidates.append(hr_extra)
            seen_queries.add(hr_extra["query"].lower())
    elif normalized_role == "it_admin" and len(candidates) < 2:
        it_extra = {
            "label": "Open IT tickets",
            "query": "Show all open IT support tickets.",
        }
        if it_extra["query"].lower() not in seen_queries:
            candidates.append(it_extra)
            seen_queries.add(it_extra["query"].lower())

    for chip in FOLLOW_UP_SUGGESTIONS["fallback"]:
        if len(candidates) >= 2:
            break
        chip_key = chip["query"].strip().lower()
        if chip_key not in seen_queries:
            seen_queries.add(chip_key)
            candidates.append({"label": chip["label"], "query": chip["query"]})

    return candidates[:3]
