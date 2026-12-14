"""Per-company policy upload, validation, and vector re-indexing."""

from __future__ import annotations

import re
import shutil
import tempfile
from pathlib import Path
from typing import Any

from src.helpdesk.config import settings
from src.helpdesk.mcp_server.db import validate_company_id
from src.helpdesk.rag.chunker import chunk_markdown_file
from src.helpdesk.rag.retriever import ChromaRetriever

ALLOWED_POLICY_EXTENSIONS = {".md", ".txt"}
MAX_POLICY_FILE_BYTES = 1_048_576  # 1 MiB
SAFE_FILENAME_REGEX = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9._-]{0,127}$")


class PolicyUploadError(ValueError):
    """Raised when an uploaded policy file fails validation."""

    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.status_code = status_code


def validate_policy_filename(filename: str | None) -> str:
    """Validate and return a safe single-segment policy filename (.md or .txt)."""
    if not filename or not isinstance(filename, str):
        raise PolicyUploadError("Filename is required.", status_code=400)
    if "/" in filename or "\\" in filename or ".." in filename or "\x00" in filename:
        raise PolicyUploadError("Unsafe filename path characters are not allowed.", status_code=400)

    clean_name = Path(filename).name.strip()
    if not SAFE_FILENAME_REGEX.match(clean_name):
        raise PolicyUploadError(
            "Filename must use only letters, numbers, '.', '_', and '-' (max 128 chars).",
            status_code=400,
        )

    suffix = Path(clean_name).suffix.lower()
    if suffix not in ALLOWED_POLICY_EXTENSIONS:
        raise PolicyUploadError(
            "Unsupported file type. Only .md and .txt policy files are allowed.",
            status_code=400,
        )
    return clean_name


def upload_and_index_policy(
    *,
    company_id: str,
    filename: str | None,
    raw_bytes: bytes,
    policies_dir: Path | str | None = None,
    persist_dir: Path | str | None = None,
) -> dict[str, Any]:
    """Save a validated policy file under company_id and replace its chunks in ChromaDB."""
    clean_cid = validate_company_id(company_id)
    safe_name = validate_policy_filename(filename)

    if len(raw_bytes) > MAX_POLICY_FILE_BYTES:
        raise PolicyUploadError(
            f"Policy file exceeds maximum size of {MAX_POLICY_FILE_BYTES} bytes.",
            status_code=413,
        )
    if not raw_bytes:
        raise PolicyUploadError("Uploaded policy file is empty.", status_code=400)

    try:
        text = raw_bytes.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise PolicyUploadError("Policy file must be valid UTF-8 text.", status_code=400) from exc

    if not text.strip():
        raise PolicyUploadError("Uploaded policy file contains only whitespace.", status_code=400)

    with tempfile.TemporaryDirectory() as tmpdir:
        staged_path = Path(tmpdir) / safe_name
        staged_path.write_text(text, encoding="utf-8")
        chunks = chunk_markdown_file(staged_path)

    retriever = ChromaRetriever(
        persist_dir=persist_dir or settings.chroma_persist_dir,
        company_id=clean_cid,
        create_if_missing=True,
    )
    old_snapshot = retriever.get_raw_by_source(safe_name)
    try:
        # Replace any previously indexed chunks for this source filename
        retriever.delete_by_source(safe_name)
        indexed = retriever.add_chunks(chunks)
    except Exception:
        # Roll back to previous vectors if re-indexing fails; disk file was not touched yet
        retriever.delete_by_source(safe_name)
        retriever.restore_raw(old_snapshot)
        raise

    base_dir = Path(policies_dir or settings.policies_dir) / clean_cid
    base_dir.mkdir(parents=True, exist_ok=True)
    dest_path = base_dir / safe_name
    dest_path.write_text(text, encoding="utf-8")

    return {
        "company_id": clean_cid,
        "filename": safe_name,
        "chunks_indexed": indexed,
    }


def delete_company_vectors_and_files(
    *,
    company_id: str,
    policies_dir: Path | str | None = None,
    persist_dir: Path | str | None = None,
) -> dict[str, bool]:
    """Delete a company's ChromaDB collection and uploaded policy directory."""
    clean_cid = validate_company_id(company_id)
    retriever = ChromaRetriever(
        persist_dir=persist_dir or settings.chroma_persist_dir,
        company_id=clean_cid,
        create_if_missing=False,
    )
    vectors_deleted = retriever.delete_collection()

    base_dir = Path(policies_dir or settings.policies_dir).resolve()
    company_dir = (base_dir / clean_cid).resolve()
    files_deleted = False
    if company_dir.parent == base_dir and company_dir.is_dir():
        shutil.rmtree(company_dir)
        files_deleted = True

    return {
        "vectors_deleted": vectors_deleted,
        "policy_files_deleted": files_deleted,
    }
