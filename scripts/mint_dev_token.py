"""Development-only helper to mint signed HS256 JWTs for local testing."""

from __future__ import annotations

import argparse
import sys

from src.helpdesk.api.auth import mint_jwt_token
from src.helpdesk.config import settings


def main() -> None:
    """Mint a short-lived development JWT using COMPANY_JWT_SECRETS from .env."""
    if settings.app_env.lower().strip() == "production":
        print("Error: mint_dev_token.py is disabled when APP_ENV=production.", file=sys.stderr)
        sys.exit(1)

    secrets_map = settings.get_company_jwt_secrets()
    if not secrets_map:
        print(
            "Error: COMPANY_JWT_SECRETS must be set in .env before minting tokens.",
            file=sys.stderr,
        )
        sys.exit(1)

    parser = argparse.ArgumentParser(description="Mint a development JWT for the Helpdesk API.")
    parser.add_argument(
        "--company",
        required=True,
        help="Company ID (e.g., acme_robotics or nova_foods)",
    )
    parser.add_argument("--user", required=True, help="Employee ID (e.g., E102)")
    parser.add_argument(
        "--role",
        default="employee",
        choices=["employee", "hr", "it_admin"],
        help="User role (default: employee)",
    )
    parser.add_argument(
        "--ttl", type=int, default=3600, help="Token TTL in seconds (default: 3600)"
    )
    args = parser.parse_args()
    if args.ttl <= 0 or args.ttl > 3600:
        print("Error: --ttl must be between 1 and 3600 seconds.", file=sys.stderr)
        sys.exit(1)

    secret = secrets_map.get(args.company.strip().lower())
    if not secret:
        print(f"Error: No signing secret configured for company '{args.company}'.", file=sys.stderr)
        sys.exit(1)

    token = mint_jwt_token(
        company_id=args.company,
        employee_id=args.user,
        role=args.role,
        secret=secret,
        issuer=settings.jwt_issuer,
        audience=settings.jwt_audience,
        expires_in_seconds=args.ttl,
    )
    print(token)


if __name__ == "__main__":
    main()
