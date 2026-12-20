# IT Support Process Policy

**Organization:** Samy Web Technologies  
**Document ID:** SWT-IT-POL-010  
**Version:** 2.0  
**Effective Date:** January 1, 2026  
**Owner:** IT Operations & IT Lead  
**Applies To:** All employees, contractors, and interns requesting IT support at Samy Web Technologies

## 1. Purpose and Scope

This policy defines how employees submit IT support requests, the Service Level Agreements (SLAs) for response and resolution by priority level, escalation procedures, and the software installation approval process.

## 2. Ticket Submission Channels

All IT incidents and service requests must be logged so they can be tracked against SLA targets:

- **Primary Channel — IT Helpdesk Portal:** `https://helpdesk.samywebtech.example` (preferred for fastest routing and SLA tracking)
- **Email Channel:** `it-support@samywebtech.example` (automatically creates a tracked ticket)
- **Emergency / Security Incidents Only:** For **CRITICAL** incidents (e.g., lost/stolen laptop, active phishing compromise, or company-wide outage), open a portal ticket AND notify `#it-emergency` on Slack or email `it-security@samywebtech.example` immediately.

Direct Slack DMs to individual IT engineers should **not** be used to bypass ticket creation.

## 3. Priority Levels and SLA Targets

IT Support assigns ticket priority based on business impact and urgency, adhering to the following SLAs:

| Priority | Example Scenarios | Initial Response SLA | Resolution SLA |
|---|---|---|---|
| **CRITICAL** | Production/company-wide outage, active security breach, suspected compromised credentials, lost or stolen laptop (must be reported within 2 hours per `device_endpoint_security_policy.md`) | **15 minutes** | **4 hours** |
| **HIGH** | Individual user completely blocked from working (laptop won't boot, WireGuard VPN broken during core hours, SSO/MFA lockout after SSPR failure) | **1 hour** | **8 hours** |
| **MEDIUM** | Degraded performance, software installation from approved catalog, secondary monitor/docking issue, non-blocking access request | **4 hours** | **2 business days** |
| **LOW** | General "how-to" questions, minor cosmetic tweaks, future hardware refresh inquiries, non-urgent documentation updates | **1 business day** | **5 business days** |

*Note:* Business hours follow `working_hours_holidays_policy.md` (Monday–Friday, **10:00 AM–4:00 PM IST** core hours; flexible 9:00 AM–7:00 PM IST support window). **CRITICAL** incidents are handled 24×7 via on-call rotation.

## 4. Escalation Path

If a ticket is approaching or has breached its SLA, or if business urgency increases, follow this escalation path:

1. **Level 1 — Assigned IT Support Engineer:** First point of contact; handles triage, account unlocks, standard software installs, and hardware swaps.
2. **Level 2 — IT Lead (`it-lead@samywebtech.example`):** Escalate here if a **HIGH** or **MEDIUM** ticket breaches SLA, if a workaround is inadequate, or if manager approval is stalled. Comment `@IT-Lead` on the ticket or email the ticket ID.
3. **Level 3 — Head of IT & Security / CTO:** Handles unresolved **CRITICAL** security incidents, infrastructure-wide outages, or policy exception requests.

## 5. Standard Software Install Catalog

To protect endpoints from malware and licensing violations, software installation follows two tracks:

### 5.1 Approved Software Catalog (Fast-Track)
Pre-approved tools vetted by IT Security may be installed via self-service MDM or a **MEDIUM** IT ticket (no extra security review required):
- **Development:** VS Code, JetBrains IDEs (company-licensed), Git, Docker Desktop (licensed), Node.js LTS, Python 3.x, Postman
- **Browsers & Collaboration:** Google Chrome, Mozilla Firefox, Slack, Zoom
- **Security & Productivity:** WireGuard VPN client, approved password manager (1Password/Bitwarden Enterprise), Google Authenticator / Authy, Microsoft Office / Google Workspace

### 5.2 Unapproved Software (Security Review Required)
Any software, CLI package, IDE plugin, or browser extension **not** on the approved catalog requires:
1. A ticket submitted via the Helpdesk portal specifying vendor name, version, official download URL, licensing cost, and business justification.
2. **Reporting Manager** approval (if paid license).
3. **IT Security review** (checking CVE history, telemetry/data-sharing terms, open-source license compliance, and endpoint compatibility).

Typical security review turnaround is **3–5 business days**. Installing pirated, cracked, or unvetted software from unofficial sources is strictly prohibited.

## 6. Related Policies

- Account lockouts (5 failed attempts / 15-min cooldown or SSPR) & MFA: `password_access_policy.md`
- Full-disk encryption, 5-min auto-lock, patching (7 days / 48 hrs critical), USB ban, 2-hr lost device report: `device_endpoint_security_policy.md`
- Pre-joining IT provisioning (3 days before Day 1): `onboarding_policy.md`
