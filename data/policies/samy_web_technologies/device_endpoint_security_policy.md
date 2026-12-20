# Device and Endpoint Security Policy

**Organization:** Samy Web Technologies  
**Document ID:** SWT-SEC-POL-006  
**Version:** 2.0  
**Effective Date:** January 1, 2026  
**Owner:** IT Security  
**Applies To:** All employees, contractors, and interns using Samy Web Technologies devices

## 1. Purpose and Scope

This policy establishes mandatory security controls for company-issued laptops, workstations, and approved endpoints used to access Samy Web Technologies and client data.

## 2. Company-Issued Devices and Full-Disk Encryption

- Only **company-issued laptops** provisioned by IT (see `onboarding_policy.md` and `home_office_stipend_policy.md`) may be used to store or process corporate source code, credentials, or client data.
- **Full-Disk Encryption (FDE):** All laptops must have full-disk encryption enabled at all times:
  - **Windows:** **BitLocker** with recovery key escrowed in corporate MDM
  - **macOS:** **FileVault** with recovery key escrowed in corporate MDM
- Disabling, bypassing, or tampering with disk encryption, MDM agents, or endpoint detection and response (EDR) software is strictly prohibited.

## 3. Screen Lock and Physical Security

- **Auto-Lock Timeout:** All laptops and managed workstations must automatically lock after **5 minutes of inactivity** and require re-authentication (password or biometric) upon wake.
- Employees must manually lock their screens (`Win+L` or `Ctrl+Cmd+Q`) whenever stepping away from their desk in the office or in any shared space.
- Devices must never be left unattended in unlocked vehicles, cafés, airports, or co-working spaces.

## 4. Operating System Updates and Patching

- **Standard OS Updates:** Routine operating system and browser updates must be installed **within 7 calendar days** of release by IT/MDM.
- **Critical Security Patches:** Emergency or zero-day critical security patches flagged by IT Security must be applied **within 48 hours** of notification.
- Managed laptops may enforce automatic restarts after the grace period to maintain fleet compliance.

## 5. Removable Media and USB Mass Storage

- **USB Mass Storage Disabled by Default:** Writing to or booting from external USB flash drives, thumb drives, and unencrypted external hard disks is **disabled by default** via MDM policy to prevent data exfiltration and malware infection.
- **Temporary Exception:** If a project genuinely requires external storage (e.g., large offline media transfer), submit a ticket to the IT Helpdesk with business justification. Approved exceptions are time-bound and require encrypted media.
- Use approved cloud storage or internal Git/artifact repositories for routine file sharing instead of physical drives.

## 6. Network Security on Endpoints

- Endpoints must connect via the corporate **WireGuard VPN** whenever connected to public, hotel, airport, café, or untrusted Wi-Fi networks (see `remote_hybrid_work_policy.md`).
- Personal hotspots are preferred over open public Wi-Fi when traveling, with WireGuard VPN still enabled.
- Endpoint authentication must comply with `password_access_policy.md` (14-character minimum, 90-day expiry, 5-attempt lockout, mandatory TOTP/hardware MFA).

## 7. Lost, Stolen, or Compromised Devices

- Any lost, stolen, misplaced, or physically tampered company device must be **reported to IT Support within 2 hours** of discovery.
- Immediately contact `it-security@samywebtech.example` or open a **CRITICAL** ticket via the Helpdesk portal/emergency hotline (15-minute response SLA per `it_support_process_policy.md`) so IT can trigger remote lock, session revocation, credential rotation, and remote wipe if required.
- For theft incidents, employees must also file a local police report (FIR) within 24 hours and share a copy with IT and HR for insurance documentation.

## 8. Software Installation

Only software listed in the approved software catalog may be installed without additional review. Requests for unapproved developer tools, browser extensions, or third-party utilities follow the security review workflow in `it_support_process_policy.md`.
