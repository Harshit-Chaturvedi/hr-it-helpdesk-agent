# Password and Access Control Policy

**Organization:** Samy Web Technologies  
**Document ID:** SWT-SEC-POL-005  
**Version:** 2.0  
**Effective Date:** January 1, 2026  
**Owner:** IT Security  
**Applies To:** All employees, contractors, interns, and service account owners accessing Samy Web Technologies systems

## 1. Purpose and Scope

This policy establishes mandatory standards for authentication, password complexity, rotation, multi-factor authentication (MFA), and account lockout across all corporate identity providers, email, Slack, Git repositories, VPN, cloud consoles, and client-facing systems.

## 2. Password Complexity and Composition

All corporate passwords must meet the following minimum requirements:
- **Minimum Length:** **14 characters**
- **Character Mix:** Must include at least **one uppercase letter** (`A–Z`), **one lowercase letter** (`a–z`), **one digit** (`0–9`), and **one special symbol** (e.g., `!@#$%^&*()-_=+`)
- **Prohibited Content:** Must not contain the user's name, username, employee ID, company name (`samy`), or common dictionary words/patterns (e.g., `Password@12345`, `Welcome@2026!`)

Passphrases combining unrelated words with numbers and symbols are strongly encouraged for memorability and strength.

## 3. Password Expiry and Reuse History

- **Expiry:** Standard user account passwords expire every **90 calendar days**. Automated reminders are sent 14, 7, and 1 day prior to expiry.
- **Password Reuse:** Users may **not reuse any of their last 6 passwords**.
- **Password Managers:** Employees should store unique passwords in the company-approved password manager rather than in spreadsheets, sticky notes, or browser plain-text exports.

## 4. Account Lockout and Unlock Procedure

- **Lockout Threshold:** An account is automatically locked after **5 consecutive failed login attempts**.
- **Cooldown / Unlock Options:**
  - Wait for the automatic **15-minute cooldown period**, after which login attempts may resume, **OR**
  - Use the **Self-Service Password Reset (SSPR)** portal verified via MFA to unlock immediately.
- If repeated unexpected lockouts occur, report the incident to IT Support (`it-support@samywebtech.example`) as a potential brute-force or credential-stuffing attempt.

## 5. Mandatory Multi-Factor Authentication (MFA)

- **Requirement:** MFA is **mandatory** for all corporate accounts, including SSO, email, Slack, Git/CI-CD, **WireGuard VPN**, and cloud infrastructure consoles (AWS/GCP/Azure).
- **Approved Factors:**
  - **TOTP Authenticator Apps** (e.g., Google Authenticator, Authy, Microsoft Authenticator, or 1Password TOTP)
  - **Hardware Security Keys** (FIDO2/WebAuthn keys such as YubiKey — required for privileged/production admin accounts)
- **Disallowed Primary Factors:** SMS OTP is **not** approved as the primary MFA factor for corporate or production access due to SIM-swap risks.

## 6. Zero Credential Sharing and Least Privilege

- **Zero Credential Sharing:** Sharing passwords, MFA recovery codes, API keys, SSH private keys, or active session tokens with colleagues, managers, or clients is **strictly prohibited**. Each individual must authenticate using their own uniquely assigned account.
- **Least Privilege:** Access to production databases, client repositories, and admin dashboards is granted strictly on a need-to-know basis and reviewed quarterly.
- **Temporary Credentials:** Shared test or service credentials, where technically unavoidable, must be stored exclusively in the enterprise secrets vault and rotated every 90 days or immediately upon team offboarding.

## 7. Incident Reporting

If you suspect your password, MFA seed, or API token has been compromised, rotate the credential immediately and open a **CRITICAL** ticket via the IT Helpdesk (15-minute response SLA per `it_support_process_policy.md`).
