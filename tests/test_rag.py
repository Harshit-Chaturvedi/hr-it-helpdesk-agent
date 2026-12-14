"""Unit tests for RAG chunking, vector retrieval, and policy QA."""

from __future__ import annotations

from src.helpdesk.contracts import Chunk
from src.helpdesk.rag.chunker import chunk_markdown_text
from src.helpdesk.rag.qa import POLICY_UNKNOWN_MESSAGE, answer_policy_question
from src.helpdesk.rag.retriever import ChromaRetriever

SAMPLE_MD = """# HR Sample Policy

## 1. Remote Work Stipend
Employees are eligible for a $500 one-time home office setup stipend.

## 2. Core Collaboration Hours
Remote employees must be available from 10:00 AM to 4:00 PM local time.
"""


def test_chunker_sections_and_provenance() -> None:
    chunks = chunk_markdown_text(SAMPLE_MD, source_name="sample_policy.md")
    assert len(chunks) == 2
    assert chunks[0].source == "sample_policy.md"
    assert "Remote Work Stipend" in chunks[0].section
    assert "$500" in chunks[0].text

    assert chunks[1].source == "sample_policy.md"
    assert "Core Collaboration Hours" in chunks[1].section
    assert "10:00 AM" in chunks[1].text


def test_retriever_in_memory_search() -> None:
    retriever = ChromaRetriever(in_memory=True, collection_name="test_collection")
    chunks = [
        Chunk(
            chunk_id="c1",
            source="leave_policy.md",
            section="Sick Leave",
            text="Employees get 12 days of paid sick leave per year.",
        ),
        Chunk(
            chunk_id="c2",
            source="device_policy.md",
            section="Screen Lock",
            text="Computers automatically lock after 5 minutes of inactivity.",
        ),
    ]
    retriever.add_chunks(chunks)

    results = retriever.search("how many days of sick leave do I get?", top_k=2)
    assert len(results) > 0
    assert results[0].chunk_id == "c1"
    assert "leave_policy.md" in results[0].source
    assert results[0].score > 0.3


def test_qa_answer_known() -> None:
    retriever = ChromaRetriever(in_memory=True, collection_name="test_qa_known")
    retriever.add_chunks(
        [
            Chunk(
                chunk_id="c1",
                source="leave_policy.md",
                section="Maternity Leave",
                text="Female employees are eligible for 26 weeks of fully paid maternity leave.",
            )
        ]
    )

    answer = answer_policy_question(
        "What is the maternity leave duration?", retriever, threshold=0.3
    )
    assert answer.is_known is True
    assert len(answer.citations) >= 1
    assert answer.citations[0].source == "leave_policy.md"
    assert answer.citations[0].section == "Maternity Leave"
    assert "26 weeks" in answer.answer


def test_qa_answer_unknown_threshold() -> None:
    retriever = ChromaRetriever(in_memory=True, collection_name="test_qa_unknown")
    retriever.add_chunks(
        [
            Chunk(
                chunk_id="c1",
                source="leave_policy.md",
                section="Annual Leave",
                text="Employees accrue 18 days of annual leave.",
            )
        ]
    )

    # Asking about completely unrelated velociraptors with high threshold
    answer = answer_policy_question(
        "Can I bring a pet velociraptor to the office?", retriever, threshold=0.7
    )
    assert answer.is_known is False
    assert answer.answer == POLICY_UNKNOWN_MESSAGE
    assert len(answer.citations) == 0


def test_per_company_retriever_isolation() -> None:
    """Each company has its own collection and cross-company search fails closed."""
    import pytest

    acme = ChromaRetriever(in_memory=True, company_id="acme_robotics")
    nova = ChromaRetriever(in_memory=True, company_id="nova_foods")
    assert acme.collection_name == "policies_acme_robotics"
    assert nova.collection_name == "policies_nova_foods"

    acme.add_chunks(
        [
            Chunk(
                chunk_id="a1",
                source="leave_policy.md",
                section="Annual Leave",
                text="Acme Robotics employees accrue 18 days of annual leave.",
            )
        ]
    )
    nova.add_chunks(
        [
            Chunk(
                chunk_id="n1",
                source="food_safety_policy.md",
                section="Cold Storage",
                text="Nova Foods cold-storage staff must wear thermal PPE.",
            )
        ]
    )

    acme_res = acme.search("cold storage thermal PPE", top_k=2)
    assert all("Nova Foods" not in c.text for c in acme_res)

    nova_res = nova.search("cold storage thermal PPE", top_k=2)
    assert len(nova_res) == 1
    assert "Nova Foods" in nova_res[0].text

    with pytest.raises(ValueError, match="Cross-company"):
        acme.search("annual leave", company_id="nova_foods")

    with pytest.raises(ValueError, match="company_id is required"):
        ChromaRetriever(in_memory=True)


def test_unknown_company_search_does_not_create_collection(tmp_path) -> None:
    """Searching for an unknown company must return [] without creating an empty collection."""
    retriever = ChromaRetriever(
        persist_dir=tmp_path, company_id="unknown_co", create_if_missing=False
    )
    assert retriever.collection is None
    assert retriever.search("leave policy") == []
    existing_names = [c.name for c in retriever.client.list_collections()]
    assert "policies_unknown_co" not in existing_names
