"""Markdown policy chunker preserving document source and section hierarchy."""

from __future__ import annotations

import hashlib
import re
from pathlib import Path

from src.helpdesk.contracts import Chunk


def _slugify(text: str) -> str:
    """Convert text to a URL/ID friendly slug."""
    slug = re.sub(r"[^\w\s-]", "", text).strip().lower()
    return re.sub(r"[-\s]+", "-", slug)


def chunk_markdown_text(
    text: str,
    source_name: str,
    max_chunk_chars: int = 1200,
) -> list[Chunk]:
    """Parse markdown text and produce Chunk objects with section metadata.

    Splits text across H1/H2/H3 headers so that each chunk belongs to a specific
    policy section and maintains provenance.
    """
    lines = text.splitlines()
    chunks: list[Chunk] = []

    doc_title = Path(source_name).stem.replace("_", " ").title()
    current_h1 = doc_title
    current_section = doc_title
    current_lines: list[str] = []

    def flush_chunk(section_name: str, lines_to_flush: list[str]) -> None:
        body = "\n".join(lines_to_flush).strip()
        if not body:
            return

        # If body is longer than max_chunk_chars, break by paragraphs
        paragraphs = [p.strip() for p in body.split("\n\n") if p.strip()]
        accumulated: list[str] = []
        part_idx = 1

        for para in paragraphs:
            current_len = sum(len(p) for p in accumulated) + len(para)
            if accumulated and current_len > max_chunk_chars:
                body_text = "\n\n".join(accumulated).strip()
                chunk_body = f"### {section_name}\n\n{body_text}"
                cid_input = f"{source_name}:{section_name}:{part_idx}:{chunk_body[:50]}"
                cid = hashlib.sha256(cid_input.encode("utf-8")).hexdigest()[:12]
                chunks.append(
                    Chunk(
                        chunk_id=f"chk_{cid}",
                        source=source_name,
                        section=section_name,
                        text=chunk_body,
                        metadata={
                            "source": source_name,
                            "section": section_name,
                            "part": part_idx,
                        },
                    )
                )
                part_idx += 1
                accumulated = [para]
            else:
                accumulated.append(para)

        if accumulated:
            body_text = "\n\n".join(accumulated).strip()
            chunk_body = f"### {section_name}\n\n{body_text}"
            cid_input = f"{source_name}:{section_name}:{part_idx}:{chunk_body[:50]}"
            cid = hashlib.sha256(cid_input.encode("utf-8")).hexdigest()[:12]
            chunks.append(
                Chunk(
                    chunk_id=f"chk_{cid}",
                    source=source_name,
                    section=section_name,
                    text=chunk_body,
                    metadata={
                        "source": source_name,
                        "section": section_name,
                        "part": part_idx,
                    },
                )
            )

    for line in lines:
        h1_match = re.match(r"^#\s+(.+)$", line)
        h2_match = re.match(r"^##\s+(.+)$", line)
        h3_match = re.match(r"^###\s+(.+)$", line)

        if h1_match:
            flush_chunk(current_section, current_lines)
            current_lines = []
            current_h1 = h1_match.group(1).strip()
            current_section = current_h1
        elif h2_match:
            flush_chunk(current_section, current_lines)
            current_lines = []
            h2_title = h2_match.group(1).strip()
            current_section = f"{current_h1} > {h2_title}"
        elif h3_match:
            flush_chunk(current_section, current_lines)
            current_lines = []
            h3_title = h3_match.group(1).strip()
            current_section = f"{current_section} > {h3_title}"
        else:
            current_lines.append(line)

    flush_chunk(current_section, current_lines)
    return chunks


def chunk_markdown_file(file_path: Path | str) -> list[Chunk]:
    """Read a markdown policy file and chunk it with header-aware sections."""
    path = Path(file_path)
    if not path.is_file():
        raise FileNotFoundError(f"Policy file not found: {file_path}")

    text = path.read_text(encoding="utf-8")
    return chunk_markdown_text(text, source_name=path.name)
