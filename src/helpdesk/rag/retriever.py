"""ChromaDB-backed vector retriever implementing the Retriever protocol."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import chromadb
from chromadb.api import ClientAPI
from chromadb.utils import embedding_functions

from src.helpdesk.config import settings
from src.helpdesk.contracts import Chunk, Retriever


class ChromaRetriever(Retriever):
    """Vector database retriever utilizing ChromaDB and default embedding functions."""

    def __init__(
        self,
        persist_dir: Path | str | None = None,
        collection_name: str = "helpdesk_policies",
        in_memory: bool = False,
    ) -> None:
        self.collection_name = collection_name
        self.embedding_fn = embedding_functions.DefaultEmbeddingFunction()

        if in_memory:
            self.client: ClientAPI = chromadb.Client()
        else:
            db_dir = Path(persist_dir or settings.chroma_persist_dir)
            db_dir.mkdir(parents=True, exist_ok=True)
            self.client = chromadb.PersistentClient(path=str(db_dir))

        self.collection = self.client.get_or_create_collection(
            name=self.collection_name,
            embedding_function=self.embedding_fn,
            metadata={"hnsw:space": "cosine"},
        )

    def add_chunks(self, chunks: list[Chunk]) -> int:
        """Add or update a list of document chunks into the collection."""
        if not chunks:
            return 0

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
            metadatas.append(meta)

        self.collection.upsert(
            ids=ids,
            documents=documents,
            metadatas=metadatas,
        )
        return len(chunks)

    def search(self, query: str, top_k: int = 3) -> list[Chunk]:
        """Search the collection for chunks matching the query string.

        Returns chunks ordered by descending similarity score.
        """
        count = self.collection.count()
        if count == 0:
            return []

        actual_k = min(top_k, count)
        results = self.collection.query(
            query_texts=[query],
            n_results=actual_k,
            include=["documents", "metadatas", "distances"],
        )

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

            # Cosine distance: 0 = exact match, 1 = orthogonal, 2 = opposite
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

        # Sort descending by score
        chunks.sort(key=lambda c: c.score, reverse=True)
        return chunks
