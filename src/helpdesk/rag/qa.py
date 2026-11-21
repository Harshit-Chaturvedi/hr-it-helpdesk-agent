"""Policy question answering with source and section citations."""

from __future__ import annotations

from typing import Any

from src.helpdesk.config import settings
from src.helpdesk.contracts import Citation, PolicyAnswer, Retriever

POLICY_UNKNOWN_MESSAGE = (
    "I don't know the answer to this question based on the official company HR and IT policies. "
    "Please contact HR People Operations or the IT Helpdesk directly for guidance on this matter."
)


def format_context_for_llm(chunks: list[Any]) -> str:
    """Format chunks into a structured context string for prompt injection."""
    blocks: list[str] = []
    for i, c in enumerate(chunks, 1):
        blocks.append(
            f"--- Document Excerpt {i} ---\n"
            f"Source File: {c.source}\n"
            f"Section: {c.section}\n"
            f"Content:\n{c.text}\n"
        )
    return "\n".join(blocks)


def answer_policy_question(
    query: str,
    retriever: Retriever,
    llm: Any = None,
    threshold: float | None = None,
) -> PolicyAnswer:
    """Retrieve relevant policy chunks and answer the question with explicit citations.

    If retrieval confidence is lower than threshold, returns an explicit 'I don't know'
    refusal without hallucinating.
    """
    effective_threshold = (
        threshold if threshold is not None else settings.similarity_threshold
    )
    chunks = retriever.search(query, top_k=3)

    # If no chunks retrieved or top chunk score is below similarity threshold
    if not chunks or chunks[0].score < effective_threshold:
        return PolicyAnswer(
            answer=POLICY_UNKNOWN_MESSAGE,
            citations=[],
            confidence=chunks[0].score if chunks else 0.0,
            is_known=False,
        )

    # Deduplicate citations while preserving order
    citations: list[Citation] = []
    seen: set[tuple[str, str]] = set()
    for c in chunks:
        key = (c.source, c.section)
        if key not in seen:
            seen.add(key)
            citations.append(Citation(source=c.source, section=c.section))

    # If LLM model is provided, use it to synthesize answer
    if llm is not None:
        try:
            from langchain_core.messages import HumanMessage, SystemMessage

            system_prompt = (
                "You are an enterprise HR/IT Helpdesk Assistant. Answer the user's question "
                "strictly using ONLY the provided official policy excerpts below. "
                "Always cite the source document name and section title in your answer. "
                "If the context does not contain enough information to answer, say: "
                f"'{POLICY_UNKNOWN_MESSAGE}'. Do NOT speculate or invent policies."
            )
            context_str = format_context_for_llm(chunks)
            user_prompt = f"Question: {query}\n\nOfficial Excerpts:\n{context_str}"

            response = llm.invoke(
                [SystemMessage(content=system_prompt), HumanMessage(content=user_prompt)]
            )
            answer_text = (
                response.content if hasattr(response, "content") else str(response)
            )

            return PolicyAnswer(
                answer=str(answer_text).strip(),
                citations=citations,
                confidence=chunks[0].score,
                is_known=True,
            )
        except Exception:
            # Fallback to direct synthesis if LLM invocation fails
            pass

    # Direct extractive synthesis fallback when running offline or without LLM
    top_chunk = chunks[0]
    citation_lines = "\n".join(
        f"- **Source**: `{cit.source}` | **Section**: *{cit.section}*" for cit in citations
    )
    answer_text = (
        f"Based on the company's official policy documentation:\n\n"
        f"{top_chunk.text}\n\n"
        f"**Official Policy Citations:**\n{citation_lines}"
    )

    return PolicyAnswer(
        answer=answer_text,
        citations=citations,
        confidence=chunks[0].score,
        is_known=True,
    )
