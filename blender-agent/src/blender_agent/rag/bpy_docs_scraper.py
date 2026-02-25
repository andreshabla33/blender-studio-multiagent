"""Scraper for Blender Python API documentation — fetches and chunks docs.blender.org/api pages."""

from __future__ import annotations

import re
import urllib.request
import urllib.error
from html.parser import HTMLParser
from typing import Any

from blender_agent.logging import get_logger

logger = get_logger(__name__)

# Key bpy API documentation pages to index
BPY_DOC_URLS = [
    "https://docs.blender.org/api/current/info_overview.html",
    "https://docs.blender.org/api/current/info_quickstart.html",
    "https://docs.blender.org/api/current/info_best_practice.html",
    "https://docs.blender.org/api/current/info_tips_and_tricks.html",
    "https://docs.blender.org/api/current/info_gotcha.html",
    "https://docs.blender.org/api/current/bpy.ops.mesh.html",
    "https://docs.blender.org/api/current/bpy.ops.object.html",
    "https://docs.blender.org/api/current/bpy.ops.material.html",
    "https://docs.blender.org/api/current/bpy.ops.render.html",
    "https://docs.blender.org/api/current/bpy.ops.transform.html",
    "https://docs.blender.org/api/current/bpy.ops.uv.html",
    "https://docs.blender.org/api/current/bpy.ops.curve.html",
    "https://docs.blender.org/api/current/bpy.ops.armature.html",
    "https://docs.blender.org/api/current/bpy.ops.anim.html",
    "https://docs.blender.org/api/current/bpy.ops.import_scene.html",
    "https://docs.blender.org/api/current/bpy.ops.export_scene.html",
    "https://docs.blender.org/api/current/bpy.ops.wm.html",
    "https://docs.blender.org/api/current/bpy.types.Object.html",
    "https://docs.blender.org/api/current/bpy.types.Mesh.html",
    "https://docs.blender.org/api/current/bpy.types.Material.html",
    "https://docs.blender.org/api/current/bpy.types.Scene.html",
    "https://docs.blender.org/api/current/bpy.types.Camera.html",
    "https://docs.blender.org/api/current/bpy.types.Light.html",
    "https://docs.blender.org/api/current/bpy.types.Modifier.html",
    "https://docs.blender.org/api/current/bpy.types.NodeTree.html",
    "https://docs.blender.org/api/current/bpy.types.ShaderNode.html",
    "https://docs.blender.org/api/current/bpy.data.html",
    "https://docs.blender.org/api/current/bpy.context.html",
    "https://docs.blender.org/api/current/bpy.path.html",
    "https://docs.blender.org/api/current/bpy.utils.html",
    "https://docs.blender.org/api/current/bmesh.html",
    "https://docs.blender.org/api/current/bmesh.ops.html",
    "https://docs.blender.org/api/current/bmesh.types.html",
    "https://docs.blender.org/api/current/mathutils.html",
]


class _HTMLTextExtractor(HTMLParser):
    """Simple HTML parser that extracts visible text content."""

    def __init__(self) -> None:
        super().__init__()
        self._text_parts: list[str] = []
        self._skip_tags = {"script", "style", "nav", "footer", "header"}
        self._current_skip = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in self._skip_tags:
            self._current_skip = True

    def handle_endtag(self, tag: str) -> None:
        if tag in self._skip_tags:
            self._current_skip = False
        if tag in ("p", "div", "h1", "h2", "h3", "h4", "li", "dt", "dd", "tr"):
            self._text_parts.append("\n")

    def handle_data(self, data: str) -> None:
        if not self._current_skip:
            self._text_parts.append(data)

    def get_text(self) -> str:
        return "".join(self._text_parts)


def _fetch_page(url: str) -> str:
    """Fetch a URL and return its HTML content."""
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "BlenderAgent/0.1"})
        with urllib.request.urlopen(req, timeout=30) as resp:
            return resp.read().decode("utf-8", errors="replace")
    except (urllib.error.URLError, TimeoutError) as e:
        logger.warning("fetch_failed", url=url, error=str(e))
        return ""


def _html_to_text(html: str) -> str:
    """Extract visible text from HTML."""
    parser = _HTMLTextExtractor()
    parser.feed(html)
    text = parser.get_text()
    # Clean up whitespace
    text = re.sub(r"\n{3,}", "\n\n", text)
    text = re.sub(r" {2,}", " ", text)
    return text.strip()


def _chunk_text(text: str, chunk_size: int = 1500, overlap: int = 200) -> list[str]:
    """Split text into overlapping chunks for RAG indexing.

    Args:
        text: Full document text.
        chunk_size: Target characters per chunk.
        overlap: Characters of overlap between chunks.

    Returns:
        List of text chunks.
    """
    if len(text) <= chunk_size:
        return [text] if text.strip() else []

    chunks = []
    start = 0
    while start < len(text):
        end = start + chunk_size

        # Try to break at a paragraph or sentence boundary
        if end < len(text):
            # Look for paragraph break
            para_break = text.rfind("\n\n", start + chunk_size // 2, end + 100)
            if para_break > start:
                end = para_break
            else:
                # Look for sentence break
                sent_break = text.rfind(". ", start + chunk_size // 2, end + 50)
                if sent_break > start:
                    end = sent_break + 1

        chunk = text[start:end].strip()
        if chunk:
            chunks.append(chunk)

        start = end - overlap if end < len(text) else len(text)

    return chunks


def scrape_bpy_docs(urls: list[str] | None = None) -> list[dict[str, Any]]:
    """Scrape Blender Python API documentation pages and return chunked documents.

    Args:
        urls: List of URLs to scrape. Defaults to BPY_DOC_URLS.

    Returns:
        List of dicts with 'text', 'url', 'page_title', 'chunk_index' keys.
    """
    target_urls = urls or BPY_DOC_URLS
    all_chunks: list[dict[str, Any]] = []

    for url in target_urls:
        logger.info("scraping_bpy_doc", url=url)
        html = _fetch_page(url)
        if not html:
            continue

        text = _html_to_text(html)
        if not text or len(text) < 100:
            logger.warning("page_too_short", url=url, length=len(text))
            continue

        # Extract page title from URL
        page_name = url.split("/")[-1].replace(".html", "")

        chunks = _chunk_text(text)
        for i, chunk in enumerate(chunks):
            all_chunks.append({
                "text": chunk,
                "url": url,
                "page_title": page_name,
                "chunk_index": i,
            })

        logger.info("page_scraped", url=url, chunks=len(chunks), total_chars=len(text))

    logger.info("scraping_complete", total_pages=len(target_urls), total_chunks=len(all_chunks))
    return all_chunks
