"""RAG Indexer — CLI and programmatic interface to populate ChromaDB collections.

Usage:
    python -m blender_agent.rag.indexer --all
    python -m blender_agent.rag.indexer --examples
    python -m blender_agent.rag.indexer --docs
"""

from __future__ import annotations

import argparse
import sys

from blender_agent.logging import get_logger, setup_logging
from blender_agent.rag.bpy_docs_scraper import scrape_bpy_docs
from blender_agent.rag.bpy_examples import format_example_for_rag, get_all_examples
from blender_agent.rag.chroma_store import ChromaStore

logger = get_logger(__name__)


def index_examples(store: ChromaStore) -> int:
    """Index all curated bpy examples into ChromaDB.

    Returns:
        Number of examples indexed.
    """
    examples = get_all_examples()
    documents = []
    metadatas = []
    ids = []

    for i, ex in enumerate(examples):
        documents.append(format_example_for_rag(ex))
        metadatas.append({"category": ex["category"], "title": ex["title"]})
        ids.append(f"bpy_ex_{i:04d}")

    store.add_documents(
        collection_name="bpy_examples",
        documents=documents,
        metadatas=metadatas,
        ids=ids,
    )

    logger.info("examples_indexed", count=len(documents))
    return len(documents)


def index_docs(store: ChromaStore) -> int:
    """Scrape and index Blender Python API documentation into ChromaDB.

    Returns:
        Number of document chunks indexed.
    """
    chunks = scrape_bpy_docs()

    if not chunks:
        logger.warning("no_docs_scraped")
        return 0

    documents = []
    metadatas = []
    ids = []

    for i, chunk in enumerate(chunks):
        documents.append(chunk["text"])
        metadatas.append({
            "url": chunk["url"],
            "page_title": chunk["page_title"],
            "chunk_index": chunk["chunk_index"],
        })
        ids.append(f"bpy_doc_{i:04d}")

    store.add_documents(
        collection_name="bpy_api_docs",
        documents=documents,
        metadatas=metadatas,
        ids=ids,
    )

    logger.info("docs_indexed", chunks=len(documents))
    return len(documents)


def main() -> None:
    """CLI entry point for the RAG indexer."""
    setup_logging()

    parser = argparse.ArgumentParser(
        description="BlenderAgent RAG Indexer — populate ChromaDB with bpy knowledge"
    )
    parser.add_argument("--all", action="store_true", help="Index everything (docs + examples)")
    parser.add_argument("--examples", action="store_true", help="Index curated bpy examples only")
    parser.add_argument("--docs", action="store_true", help="Scrape and index bpy API docs only")
    parser.add_argument("--stats", action="store_true", help="Show current index statistics")

    args = parser.parse_args()

    store = ChromaStore()

    if args.stats:
        stats = store.get_stats()
        print("\n📊 RAG Index Statistics:")
        for name, count in stats.items():
            print(f"  {name}: {count} documents")
        print()
        return

    if not any([args.all, args.examples, args.docs]):
        parser.print_help()
        print("\n💡 Tip: Run with --all to index everything, or --stats to check current state.")
        return

    total = 0

    if args.all or args.examples:
        print("📚 Indexing bpy examples...")
        count = index_examples(store)
        print(f"  ✅ {count} examples indexed")
        total += count

    if args.all or args.docs:
        print("🌐 Scraping and indexing bpy API docs (this may take a few minutes)...")
        count = index_docs(store)
        print(f"  ✅ {count} doc chunks indexed")
        total += count

    print(f"\n🎉 Total: {total} documents indexed")

    stats = store.get_stats()
    print("\n📊 Final Statistics:")
    for name, count in stats.items():
        print(f"  {name}: {count} documents")


if __name__ == "__main__":
    main()
