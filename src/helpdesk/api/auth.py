"""Multi-company JWT authentication and session extraction for the FastAPI backend."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

import jwt
from fastapi import HTTPException, status

from src.helpdesk.contracts import SessionContext, UserRole
from src.helpdesk.mcp_server.db import validate_company_id, validate_employee_id

JWT_ALGORITHM = "HS256"
MAX_TOKEN_LIFETIME_SECONDS = 3600


def verify_jwt_token(
    token: str,
    *,
    company_secrets: dict[str, str],
    issuer: str,
    audience: str,
) -> SessionContext:
    """Verify a signed, expiring HS256 JWT using the company's dedicated signing secret.

    The unverified company_id claim is used ONLY to select which company's secret to
    verify with. After cryptographic verification, the verified company_id, sub, and
    role claims are used to construct SessionContext.
    """
    if not token or not token.strip():
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing bearer token.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # Read unverified company_id solely to select the tenant signing secret
    try:
        unverified = jwt.decode(
            token,
            options={"verify_signature": False, "verify_exp": False},
            algorithms=[JWT_ALGORITHM],
        )
        raw_cid = str(unverified.get("company_id", "")).strip().lower()
        lookup_cid = validate_company_id(raw_cid)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing or invalid company_id claim.",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    secret = company_secrets.get(lookup_cid)
    if not secret:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Unknown company_id.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        payload: dict[str, Any] = jwt.decode(
            token,
            secret,
            algorithms=[JWT_ALGORITHM],
            issuer=issuer,
            audience=audience,
            options={
                "require": ["exp", "iat", "sub", "role", "company_id", "iss", "aud"],
                "verify_exp": True,
                "verify_iss": True,
                "verify_aud": True,
            },
        )
    except jwt.ExpiredSignatureError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token has expired.",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc
    except jwt.InvalidTokenError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Invalid authentication token: {exc}",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    try:
        exp_val = float(payload["exp"])
        iat_val = float(payload["iat"])
    except (TypeError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token timestamp claims.",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    if exp_val <= iat_val or (exp_val - iat_val) > MAX_TOKEN_LIFETIME_SECONDS:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token lifetime exceeds maximum allowed duration (3600s).",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # Use ONLY the verified claims after signature verification
    verified_cid_raw = str(payload.get("company_id", "")).strip()
    sub = str(payload.get("sub", "")).strip()
    role_raw = str(payload.get("role", "")).strip().lower()

    try:
        verified_cid = validate_company_id(verified_cid_raw)
        clean_emp_id = validate_employee_id(sub)
        role_enum = UserRole(role_raw)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Invalid token identity claims: {exc}",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    return SessionContext(company_id=verified_cid, employee_id=clean_emp_id, role=role_enum)


def mint_jwt_token(
    *,
    company_id: str,
    employee_id: str,
    role: UserRole | str,
    secret: str,
    issuer: str,
    audience: str,
    expires_in_seconds: int = 3600,
) -> str:
    """Create a signed HS256 JWT for testing or local development."""
    if not secret or not secret.strip():
        raise ValueError("Signing secret must not be empty.")

    clean_cid = validate_company_id(company_id)
    clean_emp_id = validate_employee_id(employee_id)
    role_enum = role if isinstance(role, UserRole) else UserRole(role.lower().strip())
    now = datetime.now(UTC)

    claims = {
        "company_id": clean_cid,
        "sub": clean_emp_id,
        "role": role_enum.value,
        "iss": issuer,
        "aud": audience,
        "iat": now,
        "exp": now + timedelta(seconds=expires_in_seconds),
    }
    return jwt.encode(claims, secret, algorithm=JWT_ALGORITHM)
