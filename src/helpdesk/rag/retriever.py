"""ChromaDB-backed vector retriever with strict per-company collection isolation."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import chromadb
from chromadb.api import ClientAPI
from chromadb.utils import embedding_functions

from src.helpdesk.config import settings
from src.helpdesk.contracts import Chunk, Retriever
from src.helpdesk.mcp_server.db import validate_company_id


def collection_name_for_company(company_id: str) -> str:
    """Return the isolated ChromaDB collection name for a validated company_id."""
    return f"policies_{validate_company_id(company_id)}"


class ChromaRetriever(Retriever):
    """Vector database retriever utilizing per-company ChromaDB collections."""

    def __init__(
        self,
        persist_dir: Path | str | None = None,
        company_id: str | None = None,
        collection_name: str | None = None,
        in_memory: bool = False,
        create_if_missing: bool = True,
    ) -> None:
        if company_id is not None:
            self.company_id: str | None = validate_company_id(company_id)
            self.collection_name = collection_name or collection_name_for_company(self.company_id)
            self._allow_unscoped = False
        elif in_memory and collection_name:
            self.company_id = None
            self.collection_name = collection_name
            self._allow_unscoped = True
        else:
            raise ValueError("company_id is required for ChromaRetriever.")

        self.embedding_fn = embedding_functions.DefaultEmbeddingFunction()

        if in_memory:
            self.client: ClientAPI = chromadb.Client()
        else:
            db_dir = Path(persist_dir or settings.chroma_persist_dir)
            db_dir.mkdir(parents=True, exist_ok=True)
            self.client = chromadb.PersistentClient(path=str(db_dir))

        if create_if_missing:
            self.collection = self.client.get_or_create_collection(
                name=self.collection_name,
                embedding_function=self.embedding_fn,
                metadata={"hnsw:space": "cosine"},
            )
        else:
            try:
                self.collection = self.client.get_collection(
                    name=self.collection_name,
                    embedding_function=self.embedding_fn,
                )
            except Exception:
                self.collection = None

    def add_chunks(self, chunks: list[Chunk]) -> int:
        """Add or update a list of document chunks into the company's collection."""
        if not chunks:
            return 0
        if self.collection is None:
            self.collection = self.client.get_or_create_collection(
                name=self.collection_name,
                embedding_function=self.embedding_fn,
                metadata={"hnsw:space": "cosine"},
            )

        ids: list[str] = []
        documents: list[str] = []
        metadatas: list[dict[str, Any]] = []

        for c in chunks:
            ids.append(c.chunk_id)
            documents.append(c.text)
            meta = {
                "source": c.source,
                "section": c.section,
                **{k: str(v) for k, v in c.metadata.items() if k not in ("source", "section")},
            }
            if self.company_id is not None:
                meta["company_id"] = self.company_id
            metadatas.append(meta)

        self.collection.upsert(
            ids=ids,
            documents=documents,
            metadatas=metadatas,
        )
        return len(chunks)

    def search(self, query: str, top_k: int = 3, company_id: str | None = None) -> list[Chunk]:
        """Search the company's collection for chunks matching the query string."""
        if self.company_id is not None:
            if company_id is not None and validate_company_id(company_id) != self.company_id:
                raise ValueError("Cross-company vector search is forbidden.")
            where_filter: dict[str, Any] | None = {"company_id": self.company_id}
        elif not self._allow_unscoped:
            raise ValueError("company_id is required for vector search.")
        else:
            where_filter = None

        if self.collection is None:
            return []

        count = self.collection.count()
        if count == 0:
            return []

        actual_k = min(top_k, count)
        query_kwargs: dict[str, Any] = {
            "query_texts": [query],
            "n_results": actual_k,
            "include": ["documents", "metadatas", "distances"],
        }
        if where_filter is not None:
            query_kwargs["where"] = where_filter

        results = self.collection.query(**query_kwargs)

        chunks: list[Chunk] = []
        doc_lists = results.get("documents") or [[]]
        meta_lists = results.get("metadatas") or [[]]
        dist_lists = results.get("distances") or [[]]
        id_lists = results.get("ids") or [[]]

        docs = doc_lists[0] if doc_lists else []
        metas = meta_lists[0] if meta_lists else []
        dists = dist_lists[0] if dist_lists else []
        ids = id_lists[0] if id_lists else []

        for i, text in enumerate(docs):
            chunk_id = ids[i] if i < len(ids) else f"chk_{i}"
            meta = metas[i] if i < len(metas) else {}
            distance = dists[i] if i < len(dists) else 1.0
            similarity_score = max(0.0, min(1.0, 1.0 - distance))

            chunks.append(
                Chunk(
                    chunk_id=chunk_id,
                    source=str(meta.get("source", "unknown")),
                    section=str(meta.get("section", "General")),
                    text=text,
                    score=round(similarity_score, 4),
                    metadata=meta,
                )
            )

        chunks.sort(key=lambda c: c.score, reverse=True)
        return chunks

    def get_raw_by_source(self, source: str) -> dict[str, Any]:
        """Fetch raw ids, documents, and metadatas for a given source filename."""
        if self.collection is None:
            return {"ids": [], "documents": [], "metadatas": []}
        res = self.collection.get(where={"source": source}, include=["documents", "metadatas"])
        return {
            "ids": list(res.get("ids") or []),
            "documents": list(res.get("documents") or []),
            "metadatas": list(res.get("metadatas") or []),
        }

    def restore_raw(self, snapshot: dict[str, Any]) -> None:
        """Restore a previously captured raw snapshot into the collection."""
        ids = snapshot.get("ids") or []
        if not ids or self.collection is None:
            return
        self.collection.upsert(
            ids=ids,
            documents=snapshot.get("documents") or [],
            metadatas=snapshot.get("metadatas") or [],
        )

    def delete_by_source(self, source: str) -> None:
        """Delete all chunks for a given source filename from the company's collection."""
        if self.collection is None:
            return
        self.collection.delete(where={"source": source})

    def delete_collection(self) -> bool:
        """Delete this company's entire vector collection if it exists."""
        try:
            self.client.delete_collection(name=self.collection_name)
            self.collection = None
            return True
        except Exception:
            self.collection = None
            return False
