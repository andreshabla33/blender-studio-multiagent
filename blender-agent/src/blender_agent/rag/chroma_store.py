"""ChromaDB vector store for RAG — indexes bpy docs, examples, and user history."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import chromadb
from chromadb.config import Settings as ChromaSettings

from blender_agent.config.settings import get_settings
from blender_agent.logging import get_logger

logger = get_logger(__name__)

COLLECTIONS = {
    "bpy_api_docs": "Blender Python API documentation pages",
    "bpy_examples": "Working bpy code examples and snippets",
    "user_history": "Successful commands and code from user sessions",
    "skills_library": "Community-shared skills and recipes",
}


class ChromaStore:
    """ChromaDB wrapper for RAG knowledge retrieval.

    Manages multiple collections for different knowledge sources:
    - bpy_api_docs: Blender Python API documentation
    - bpy_examples: Working code examples
    - user_history: Successful past commands (learning from experience)
    - skills_library: Community-shared modeling recipes
    """

    def __init__(self) -> None:
        settings = get_settings()
        persist_dir = Path(settings.chroma_persist_dir)
        persist_dir.mkdir(parents=True, exist_ok=True)

        self._client = chromadb.PersistentClient(
            path=str(persist_dir),
            settings=ChromaSettings(anonymized_telemetry=False),
        )
        self._embedding_model = settings.embedding_model
        self._collections: dict[str, chromadb.Collection] = {}

        logger.info("chroma_initialized", persist_dir=str(persist_dir))

    def _get_collection(self, name: str) -> chromadb.Collection:
        """Get or create a ChromaDB collection by name."""
        if name not in self._collections:
            self._collections[name] = self._client.get_or_create_collection(
                name=name,
                metadata={"description": COLLECTIONS.get(name, "")},
            )
        return self._collections[name]

    def add_documents(
        self,
        collection_name: str,
        documents: list[str],
        metadatas: list[dict[str, Any]] | None = None,
        ids: list[str] | None = None,
    ) -> None:
        """Add documents to a collection.

        Args:
            collection_name: Target collection name.
            documents: List of text documents to index.
            metadatas: Optional metadata for each document.
            ids: Optional unique IDs (auto-generated if not provided).
        """
        collection = self._get_collection(collection_name)

        if ids is None:
            existing_count = collection.count()
            ids = [f"{collection_name}_{existing_count + i}" for i in range(len(documents))]

        collection.add(documents=documents, metadatas=metadatas, ids=ids)

        logger.info(
            "chroma_documents_added",
            collection=collection_name,
            count=len(documents),
            total=collection.count(),
        )

    def query(
        self,
        collection_name: str,
        query_text: str,
        n_results: int = 5,
        where: dict[str, Any] | None = None,
    ) -> list[dict[str, Any]]:
        """Query a collection for relevant documents.

        Args:
            collection_name: Collection to search.
            query_text: Natural language query.
            n_results: Number of results to return.
            where: Optional metadata filter.

        Returns:
            List of dicts with 'document', 'metadata', 'distance' keys.
        """
        collection = self._get_collection(collection_name)

        if collection.count() == 0:
            logger.debug("chroma_empty_collection", collection=collection_name)
            return []

        results = collection.query(
            query_texts=[query_text],
            n_results=min(n_results, collection.count()),
            where=where,
        )

        documents = []
        for i in range(len(results["ids"][0])):
            documents.append(
                {
                    "id": results["ids"][0][i],
                    "document": results["documents"][0][i] if results["documents"] else "",
                    "metadata": results["metadatas"][0][i] if results["metadatas"] else {},
                    "distance": results["distances"][0][i] if results["distances"] else 0.0,
                }
            )

        logger.debug(
            "chroma_query",
            collection=collection_name,
            query=query_text[:80],
            results_count=len(documents),
        )

        return documents

    def get_context_for_prompt(self, prompt: str, n_results: int = 5) -> str:
        """Get combined RAG context from all relevant collections for a prompt.

        Args:
            prompt: The user's natural language prompt.
            n_results: Number of results per collection.

        Returns:
            Formatted context string ready to inject into LLM prompts.
        """
        sections = []

        # Query API docs
        api_docs = self.query("bpy_api_docs", prompt, n_results=n_results)
        if api_docs:
            docs_text = "\n\n".join(d["document"] for d in api_docs)
            sections.append(f"## Blender Python API Reference\n{docs_text}")

        # Query code examples
        examples = self.query("bpy_examples", prompt, n_results=3)
        if examples:
            examples_text = "\n\n".join(d["document"] for d in examples)
            sections.append(f"## Code Examples\n{examples_text}")

        # Query user history (past successes)
        history = self.query("user_history", prompt, n_results=2)
        if history:
            history_text = "\n\n".join(d["document"] for d in history)
            sections.append(f"## Previous Successful Commands\n{history_text}")

        if not sections:
            return ""

        return "\n\n---\n\n".join(sections)

    def save_successful_command(self, prompt: str, code: str, result_summary: str) -> None:
        """Save a successful command to user history for future RAG retrieval.

        Args:
            prompt: The original user prompt.
            code: The bpy code that was executed successfully.
            result_summary: Brief description of the result.
        """
        document = f"Prompt: {prompt}\n\nCode:\n```python\n{code}\n```\n\nResult: {result_summary}"
        self.add_documents(
            "user_history",
            documents=[document],
            metadatas=[{"prompt": prompt[:200], "result": result_summary[:200]}],
        )

    def get_stats(self) -> dict[str, int]:
        """Get document counts for all collections."""
        stats = {}
        for name in COLLECTIONS:
            try:
                collection = self._get_collection(name)
                stats[name] = collection.count()
            except Exception:
                stats[name] = 0
        return stats
