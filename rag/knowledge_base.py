"""Load and chunk the markdown knowledge base in ``data/knowledge_base``.

Each file starts with a simple front-matter block::

    ---
    title: Sleep hygiene basics
    topic: sleep
    source: Centers for Disease Control and Prevention (CDC)
    url: https://www.cdc.gov/sleep/
    ---

The body is written in plain language for EmotiTrack; ``source``/``url`` point
to reputable further reading and are returned to the user as citations.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from pathlib import Path

logger = logging.getLogger(__name__)

DEFAULT_KB_DIR = Path(__file__).resolve().parent.parent / "data" / "knowledge_base"
_FRONT_MATTER_RE = re.compile(r"^---\s*\n(.*?)\n---\s*\n", re.DOTALL)


@dataclass(frozen=True)
class KnowledgeChunk:
    id: str
    text: str
    title: str
    topic: str
    source: str
    url: str

    @property
    def metadata(self) -> dict[str, str]:
        return {"text": self.text, "title": self.title, "topic": self.topic, "source": self.source, "url": self.url}


def _parse(path: Path) -> tuple[dict[str, str], str]:
    raw = path.read_text(encoding="utf-8")
    meta: dict[str, str] = {}
    match = _FRONT_MATTER_RE.match(raw)
    if match:
        for line in match.group(1).splitlines():
            if ":" in line:
                key, value = line.split(":", 1)
                meta[key.strip().lower()] = value.strip()
        raw = raw[match.end():]
    return meta, raw.strip()


def _split(text: str, chunk_size: int, chunk_overlap: int) -> list[str]:
    try:
        from langchain_text_splitters import RecursiveCharacterTextSplitter

        splitter = RecursiveCharacterTextSplitter(chunk_size=chunk_size, chunk_overlap=chunk_overlap)
        return splitter.split_text(text)
    except ImportError:
        # Fallback: paragraph packing without overlap.
        chunks, current = [], ""
        for paragraph in [p.strip() for p in text.split("\n\n") if p.strip()]:
            if current and len(current) + len(paragraph) + 2 > chunk_size:
                chunks.append(current)
                current = paragraph
            else:
                current = f"{current}\n\n{paragraph}" if current else paragraph
        if current:
            chunks.append(current)
        return chunks


def load_knowledge_base(directory: str | Path | None = None) -> list[tuple[dict[str, str], str]]:
    """Return ``(metadata, body)`` pairs for every ``*.md`` file in the directory."""
    kb_dir = Path(directory) if directory else DEFAULT_KB_DIR
    documents = [_parse(p) for p in sorted(kb_dir.glob("*.md")) if p.name.lower() != "readme.md"]
    logger.info("Loaded %d knowledge base documents from %s", len(documents), kb_dir)
    return documents


def chunk_documents(
    documents: list[tuple[dict[str, str], str]], chunk_size: int = 700, chunk_overlap: int = 80
) -> list[KnowledgeChunk]:
    """Split documents into retrievable chunks with citation metadata."""
    chunks: list[KnowledgeChunk] = []
    for doc_index, (meta, body) in enumerate(documents):
        slug = re.sub(r"[^a-z0-9]+", "-", meta.get("title", f"doc-{doc_index}").lower()).strip("-")
        for chunk_index, text in enumerate(_split(body, chunk_size, chunk_overlap)):
            chunks.append(
                KnowledgeChunk(
                    id=f"{slug}-{chunk_index}",
                    text=text,
                    title=meta.get("title", "Untitled"),
                    topic=meta.get("topic", "general"),
                    source=meta.get("source", "EmotiTrack knowledge base"),
                    url=meta.get("url", ""),
                )
            )
    return chunks
