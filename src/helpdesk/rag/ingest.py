"""Policy ingestion script to index markdown documents into ChromaDB."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from src.helpdesk.config import settings
from src.helpdesk.rag.chunker import chunk_markdown_file
from src.helpdesk.rag.retriever import ChromaRetriever


def ingest_policies(
    policies_dir: Path | str | None = None,
    persist_dir: Path | str | None = None,
) -> int:
    """Read all markdown policy files from directory and index into ChromaDB."""
    dir_path = Path(policies_dir or settings.policies_dir)
    if not dir_path.is_dir():
        print(f"Error: policies directory does not exist: {dir_path}", file=sys.stderr)
        return 0

    md_files = sorted(dir_path.glob("*.md"))
    if not md_files:
        print(f"Warning: No markdown files found in {dir_path}")
        return 0

    print(f"Found {len(md_files)} policy documents in {dir_path}:")
    for f in md_files:
        print(f"  - {f.name}")

    all_chunks = []
    for f in md_files:
        chunks = chunk_markdown_file(f)
        all_chunks.extend(chunks)
        print(f"  Chunked {f.name}: {len(chunks)} chunks")

    print(f"\nTotal chunks to index: {len(all_chunks)}")
    retriever = ChromaRetriever(persist_dir=persist_dir)
    count = retriever.add_chunks(all_chunks)
    print(
        f"Successfully indexed {count} chunks into collection '{retriever.collection_name}'."
    )
    return count


def main() -> None:
    """CLI entrypoint for policy ingestion."""
    parser = argparse.ArgumentParser(description="Ingest HR and IT policies into ChromaDB.")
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
    args = parser.parse_args()

    total = ingest_policies(args.policies_dir, args.chroma_dir)
    if total == 0:
        sys.exit(1)


if __name__ == "__main__":
    main()
