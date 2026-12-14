"""Policy ingestion script to index per-company markdown documents into ChromaDB."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import chromadb

from src.helpdesk.config import settings
from src.helpdesk.mcp_server.db import validate_company_id
from src.helpdesk.rag.chunker import chunk_markdown_file
from src.helpdesk.rag.retriever import ChromaRetriever

LEGACY_SHARED_COLLECTION = "helpdesk_policies"


def remove_legacy_shared_collection(persist_dir: Path | str | None = None) -> bool:
    """Delete the old shared 'helpdesk_policies' collection if it exists."""
    db_dir = Path(persist_dir or settings.chroma_persist_dir)
    if not db_dir.is_dir():
        return False
    client = chromadb.PersistentClient(path=str(db_dir))
    try:
        client.delete_collection(LEGACY_SHARED_COLLECTION)
        print(f"Removed legacy shared collection '{LEGACY_SHARED_COLLECTION}'.")
        return True
    except Exception:
        return False


def ingest_company_policies(
    company_id: str,
    policies_dir: Path | str,
    persist_dir: Path | str | None = None,
) -> int:
    """Index markdown policy files for a single company into its isolated collection."""
    clean_cid = validate_company_id(company_id)
    dir_path = Path(policies_dir)
    if not dir_path.is_dir():
        print(f"Error: policies directory does not exist: {dir_path}", file=sys.stderr)
        return 0

    policy_files = sorted([*dir_path.glob("*.md"), *dir_path.glob("*.txt")])
    if not policy_files:
        print(f"Warning: No policy files (.md/.txt) found in {dir_path}")
        return 0

    print(f"[{clean_cid}] Found {len(policy_files)} policy documents in {dir_path}:")
    all_chunks = []
    for f in policy_files:
        chunks = chunk_markdown_file(f)
        for c in chunks:
            c.metadata["company_id"] = clean_cid
        all_chunks.extend(chunks)
        print(f"  - {f.name}: {len(chunks)} chunks")

    retriever = ChromaRetriever(persist_dir=persist_dir, company_id=clean_cid)
    count = retriever.add_chunks(all_chunks)
    print(
        f"[{clean_cid}] Indexed {count} chunks into collection '{retriever.collection_name}'."
    )
    return count


def ingest_policies(
    policies_dir: Path | str | None = None,
    persist_dir: Path | str | None = None,
    company_id: str | None = None,
) -> int:
    """Ingest per-company policies and remove the legacy shared collection."""
    remove_legacy_shared_collection(persist_dir)
    base_dir = Path(policies_dir or settings.policies_dir)

    if company_id is not None:
        clean_cid = validate_company_id(company_id)
        target_dir = base_dir / clean_cid if (base_dir / clean_cid).is_dir() else base_dir
        return ingest_company_policies(clean_cid, target_dir, persist_dir=persist_dir)

    total = 0
    if not base_dir.is_dir():
        return 0
    # Each company has its own subdirectory: data/policies/<company_id>/*.md
    for sub in sorted(base_dir.iterdir()):
        if sub.is_dir() and (list(sub.glob("*.md")) or list(sub.glob("*.txt"))):
            total += ingest_company_policies(sub.name, sub, persist_dir=persist_dir)

    return total


def main() -> None:
    """CLI entrypoint for policy ingestion."""
    parser = argparse.ArgumentParser(description="Ingest per-company policies into ChromaDB.")
    parser.add_argument(
        "--company",
        default=None,
        help="Optional single company_id to ingest (otherwise ingests all configured companies)",
    )
    parser.add_argument(
        "--policies-dir",
        type=Path,
        default=settings.policies_dir,
        help="Path to policies directory containing .md files",
    )
    parser.add_argument(
        "--chroma-dir",
        type=Path,
        default=settings.chroma_persist_dir,
        help="Path to ChromaDB persistence directory",
    )
    parser.add_argument(
        "--allow-empty",
        action="store_true",
        help="Exit 0 if no policy documents are found yet",
    )
    args = parser.parse_args()

    total = ingest_policies(args.policies_dir, args.chroma_dir, company_id=args.company)
    if total == 0:
        if args.allow_empty:
            print("No policy documents found to index; continuing.")
            return
        sys.exit(1)


if __name__ == "__main__":
    main()
