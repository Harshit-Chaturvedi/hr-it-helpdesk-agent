"""Operator-only CLI to permanently delete all data and vectors for a company."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

from src.helpdesk.mcp_server.db import (
    DatabaseManager,
    delete_company_data_db,
    validate_company_id,
)
from src.helpdesk.rag.upload import delete_company_vectors_and_files


def run_delete_company(
    company_id: str,
    *,
    db: DatabaseManager | None = None,
    policies_dir: Path | str | None = None,
    persist_dir: Path | str | None = None,
) -> dict[str, Any] | None:
    """Prompt for exact company_id confirmation and delete all data if confirmed."""
    clean_cid = validate_company_id(company_id)
    confirmation = input(
        f"Type '{clean_cid}' to permanently delete all database records, "
        "policy files, and vectors for this company: "
    ).strip()
    if confirmation != clean_cid:
        print("Aborted: confirmation did not match.", file=sys.stderr)
        return None

    db_counts = delete_company_data_db(company_id=clean_cid, db=db)
    rag_counts = delete_company_vectors_and_files(
        company_id=clean_cid,
        policies_dir=policies_dir,
        persist_dir=persist_dir,
    )
    return {"company_id": clean_cid, **db_counts, **rag_counts}


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint for operator company deletion."""
    parser = argparse.ArgumentParser(
        description="Operator-only tool to delete all data and vectors for a company."
    )
    parser.add_argument("--company", required=True, help="Target company_id to delete.")
    args = parser.parse_args(argv)

    result = run_delete_company(args.company)
    if result is None:
        return 1
    print(f"Deleted company '{result['company_id']}': {result}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
