# IT Password and Access Management Policy

## 1. Password Complexity Requirements
All corporate user passwords must meet the following baseline requirements:
- Minimum length of 14 characters.
- Must include at least one uppercase letter, one lowercase letter, one numeric digit, and one special symbol (!@#$%^&*).
- Cannot contain the user's name, employee ID, username, or easily guessable dictionary words.
- Passwords expire every ninety (90) days and cannot match any of the previous five (5) passwords.

## 2. Multi-Factor Authentication (MFA)
Multi-Factor Authentication (MFA) via Okta Verify or Google Authenticator is mandatory for all employee accounts accessing corporate email, VPN, Git repositories, and cloud portals. SMS-based MFA is deprecated and restricted only to legacy services where hardware or app tokens are unsupported.

## 3. Password Reset and Account Lockout
Accounts are automatically locked out after five (5) consecutive failed authentication attempts. Employees can unlock their accounts or reset forgotten passwords via the Self-Service Password Reset (SSPR) portal. If SSPR fails, employees must contact the IT Helpdesk via an internal ticket or verified voice call. IT support will never ask employees for their passwords over Slack, phone, or email.

## 4. Credential Sharing Prohibitions
Sharing login credentials, API keys, or private SSH keys between employees is strictly prohibited. If shared access to a system is required, teams must utilize designated service accounts or secure secret managers (e.g., 1Password for Teams) with role-based access control.
