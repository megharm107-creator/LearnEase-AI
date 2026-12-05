"""
document_handler.py
───────────────────
Local PDF text extraction utilities.

All processing happens on the user's machine — no PDF bytes are
sent to any external service.  Only the extracted plain text is
optionally forwarded to the IBM watsonx Orchestrate agent.

Dependencies: pypdf  (pip install pypdf)
"""

from __future__ import annotations

import io
import logging
from typing import BinaryIO

logger = logging.getLogger(__name__)


# ─────────────────────────────────────────────────────────────────────────────
# Public API
# ─────────────────────────────────────────────────────────────────────────────

def extract_text_from_pdf(file: BinaryIO) -> tuple[str, str | None]:
    """
    Extract all text from an uploaded PDF file object.

    Parameters
    ──────────
    file : file-like object (e.g. from st.file_uploader or open())
        Must be readable and seekable, or at least readable.

    Returns
    ───────
    (extracted_text, error_message)
    On success  → (non-empty str, None)
    On failure  → ("", error_detail_string)
    """
    try:
        from pypdf import PdfReader  # local import keeps startup fast
    except ImportError:
        return "", (
            "pypdf is not installed. Run: pip install pypdf"
        )

    try:
        # Read bytes so we can wrap in BytesIO (supports both Streamlit
        # UploadedFile objects and regular file handles).
        raw = file.read()
        pdf_stream = io.BytesIO(raw)
        reader = PdfReader(pdf_stream)

        if reader.is_encrypted:
            return "", "PDF is password-protected. Please upload an unlocked PDF."

        pages_text: list[str] = []
        for page_num, page in enumerate(reader.pages, start=1):
            try:
                text = page.extract_text() or ""
                pages_text.append(text)
            except Exception as exc:  # pylint: disable=broad-except
                logger.warning("Could not extract text from page %d: %s", page_num, exc)
                pages_text.append("")  # keep page index alignment

        full_text = "\n\n".join(pages_text).strip()

        if not full_text:
            return "", (
                "No readable text found in this PDF. "
                "It may be a scanned image-only PDF. "
                "Try a text-based PDF or copy-paste the content directly."
            )

        logger.info(
            "Extracted %d characters from %d pages.", len(full_text), len(reader.pages)
        )
        return full_text, None

    except Exception as exc:  # pylint: disable=broad-except
        logger.exception("PDF extraction failed")
        return "", f"Failed to read PDF: {exc}"


def get_pdf_summary_text(text: str, max_chars: int = 2000) -> str:
    """
    Return a preview snippet of extracted PDF text for local display.

    Trims to `max_chars` and appends an ellipsis indicator if truncated.
    Does NOT call any AI service.
    """
    if not text:
        return "(No text extracted yet.)"
    if len(text) <= max_chars:
        return text
    return text[:max_chars] + f"\n\n… [{len(text) - max_chars:,} more characters not shown]"


def chunk_text(text: str, chunk_size: int = 3000, overlap: int = 200) -> list[str]:
    """
    Split a long text string into overlapping chunks suitable for passing to
    an AI agent that has a context-length limit.

    Parameters
    ──────────
    text       : The full document text.
    chunk_size : Maximum characters per chunk.
    overlap    : Character overlap between consecutive chunks so context is
                 not lost at boundaries.

    Returns
    ───────
    List of text chunks (strings).
    """
    if not text:
        return []

    chunks: list[str] = []
    start = 0
    while start < len(text):
        end = min(start + chunk_size, len(text))
        chunks.append(text[start:end])
        if end == len(text):
            break
        start = end - overlap  # step back by overlap for context continuity

    return chunks


def get_page_count(file: BinaryIO) -> int | None:
    """
    Return the number of pages in a PDF without extracting text.
    Returns None if the page count cannot be determined.
    """
    try:
        from pypdf import PdfReader
        raw = file.read()
        reader = PdfReader(io.BytesIO(raw))
        return len(reader.pages)
    except Exception:  # pylint: disable=broad-except
        return None
