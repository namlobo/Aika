from __future__ import annotations

import io
from pathlib import Path


class DocumentIngestError(ValueError):
    """Raised when an uploaded document cannot be parsed or is unsupported."""


SUPPORTED_EXTENSIONS = {".txt", ".md", ".markdown", ".pdf"}


def extract_text_from_bytes(filename: str, content: bytes) -> str:
    """Extract UTF-8 text from .txt, .md, or .pdf bytes."""
    ext = Path(filename).suffix.lower()
    if ext not in SUPPORTED_EXTENSIONS:
        raise DocumentIngestError(
            f"Unsupported file type '{ext}'. Supported types: .txt, .md, .pdf"
        )

    if ext in {".txt", ".md", ".markdown"}:
        try:
            return content.decode("utf-8")
        except UnicodeDecodeError:
            return content.decode("latin-1", errors="replace")

    # PDF extraction via pypdf
    try:
        from pypdf import PdfReader
    except ImportError as exc:
        raise DocumentIngestError(
            "PDF support requires pypdf. Install RAG extras: pip install -e 'backend[rag]'"
        ) from exc

    try:
        reader = PdfReader(io.BytesIO(content))
        pages = [page.extract_text() or "" for page in reader.pages]
        text = "\n\n".join(p.strip() for p in pages if p.strip())
        if not text:
            raise DocumentIngestError("No extractable text found in PDF.")
        return text
    except DocumentIngestError:
        raise
    except Exception as exc:
        raise DocumentIngestError(f"Failed to read PDF: {exc}") from exc


def chunk_text(text: str, chunk_size: int = 500, overlap: int = 80) -> list[str]:
    """Split text into overlapping character chunks aligned to whitespace where possible."""
    cleaned = " ".join(text.split())
    if not cleaned:
        return []
    if len(cleaned) <= chunk_size:
        return [cleaned]

    chunks: list[str] = []
    start = 0
    while start < len(cleaned):
        end = min(len(cleaned), start + chunk_size)
        if end < len(cleaned):
            space_idx = cleaned.rfind(" ", start + chunk_size // 2, end)
            if space_idx > start:
                end = space_idx
        chunk = cleaned[start:end].strip()
        if chunk:
            chunks.append(chunk)
        if end >= len(cleaned):
            break
        start = max(end - overlap, start + 1)
    return chunks
