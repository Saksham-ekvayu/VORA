"""
pdf_loader_patch.py

STANDALONE PDF LOADER — self-contained, drop-in replacement for whatever
function currently produces your "[LOAD] Attempt 1 / Attempt 2" log lines
inside extraction_runner.py.

WHY THIS FILE EXISTS (root cause, confirmed from your own logs):
  - ISO 27001:2005 PDF: pdfplumber correctly reported "44 pages" and pulled
    clean text -> extraction was accurate.
  - ISO 27001:2013 PDF: pdfplumber incorrectly reported "0 pages" (a known
    pdfplumber limitation on some PDF internal structures — the PDF DOES
    have a real text layer, as your own screenshots show crisp text like
    "A.5.1.1"). Because of the false "0 pages", your code fell back to
    OCR (pdf2image + pytesseract) — OCR "guesses" text from a screenshot
    of each page, and that guessing is what corrupted IDs:
        A.6.1.3 -> A.6.3    (a digit dropped)
        A.11.3.1 -> AI.3.1  ("11" misread as "I")
        9.2(a)/(b)/(c) bullets -> misread as fake IDs "9.2.c" etc.
  - control_extractor.py (the file you kept pasting) never touches PDF
    loading at all — it only receives whatever text this loader hands it.
    Its logic was correct in both runs; the INPUT text was corrupted only
    for the 2013 file, because only the 2013 file went through OCR.

WHAT THIS FIXES:
  Adds a new attempt BETWEEN pdfplumber and OCR: PyMuPDF (fitz), a
  different PDF-parsing library. It frequently succeeds on exactly the
  kind of PDF that makes pdfplumber misreport "0 pages" / near-empty
  text — without ever needing OCR, so no OCR-style corruption occurs.
  OCR remains the LAST resort, only used if both pdfplumber AND PyMuPDF
  fail (i.e. the PDF is genuinely a scanned image with no real text
  layer at all).

WHY THIS IS FULLY DYNAMIC / NOT A HARDCODED FIX:
  - No framework name, version, or control ID appears anywhere below.
  - The only decision rule is a generic "how many usable lines did we
    get" threshold (MIN_ACCEPTABLE_LINES) — this applies identically
    to ANY PDF you ever load: ISO 27001:2005, :2013, :2022, ISO 9001,
    or anything else.
  - ISO 27001:2005 is UNAFFECTED: its pdfplumber attempt already yields
    1534 lines, which clears MIN_ACCEPTABLE_LINES immediately, so this
    file never even calls PyMuPDF or OCR for it — behavior stays
    identical to what you have today.
  - ISO 9001 is UNAFFECTED for the same reason, as long as its
    pdfplumber extraction already succeeds (which your logs suggest it
    does — it's a text PDF, not the "0 pages" case).

INSTALL (once):
    pip install PyMuPDF pdf2image pytesseract --break-system-packages

INTEGRATION — only 2 lines change in extraction_runner.py:
    1) At the top of extraction_runner.py, add:
           from app.services.pdf_loader_patch import load_pdf_document
    2) Wherever you currently do your PDF loading (the block that logs
       "[LOAD] Step 3: Loading document from disk..." and eventually
       calls pdfplumber / OCR), replace that whole block with:
           chunks = load_pdf_document(file_path)
       That's it — this function returns the SAME shape your pipeline
       already expects: a list of text chunks (list[str]), ready to be
       passed straight into `extract_framework_controls(chunks, ...)`
       in control_extractor.py. Nothing downstream needs to change.
"""

import logging
from collections.abc import Callable
from typing import Any

import pdfplumber

try:
    import fitz  # PyMuPDF
except ImportError:
    fitz = None

try:
    import pytesseract
    from pdf2image import convert_from_path as _convert_from_path

    PDF_TO_IMAGE_CONVERTER: Callable[..., list[Any]] | None = _convert_from_path
except ImportError:
    pytesseract = None
    PDF_TO_IMAGE_CONVERTER = None

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------
# Tunables — generic, not tied to any framework/version.
# ---------------------------------------------------------------------

# How many non-empty lines an attempt must produce to be considered
# "successful". Below this, we treat it the same as an outright failure
# (this is what catches pdfplumber's silent "0 pages" case, which raises
# no exception — it just returns almost nothing).
MIN_ACCEPTABLE_LINES = 20

# How many lines go into each returned chunk. This only affects how many
# chunks control_extractor.py's batching sees — it does not affect
# correctness (control_extractor.py's own EXTRACTION_CHUNK_BATCH_SIZE
# batches multiple chunks together regardless of this number).
LINES_PER_CHUNK = 20

# OCR image resolution. Higher = more accurate OCR, slower. Only matters
# for the rare case where a PDF is genuinely a scanned image and OCR is
# unavoidable.
OCR_DPI = 300


def _chunk_lines(lines: list[str], lines_per_chunk: int = LINES_PER_CHUNK) -> list[str]:
    """Group a flat list of lines into chunk strings, same shape your
    pipeline already expects (a list of text blobs)."""
    chunks = []
    for i in range(0, len(lines), lines_per_chunk):
        chunk = " ".join(lines[i : i + lines_per_chunk])
        if chunk.strip():
            chunks.append(chunk)
    return chunks


def _pdfplumber_extract(file_path: str) -> list[str]:
    """Attempt 1 — same library/approach you already use."""
    lines: list[str] = []
    try:
        logger.info("[LOAD] Attempt 1: pdfplumber text extraction...")
        with pdfplumber.open(file_path) as pdf:
            page_count = len(pdf.pages)
            logger.info("[LOAD] PDF has %s pages", page_count)
            for page in pdf.pages:
                text = page.extract_text() or ""
                lines.extend(text.split("\n"))
    except (OSError, RuntimeError, ValueError, TypeError, KeyError, AttributeError) as e:
        logger.warning("[LOAD] pdfplumber attempt failed: %s", e)
        return []
    lines = [line for line in lines if line.strip()]
    if lines:
        logger.info("[LOAD]  pdfplumber extracted %s lines", len(lines))
    return lines


def _pymupdf_extract(file_path: str) -> list[str]:
    """
    NEW Attempt 1.5 — PyMuPDF (fitz). Different parser than pdfplumber;
    frequently succeeds where pdfplumber reports "0 pages" / near-empty
    text on a PDF that actually DOES have a text layer. This is what
    avoids OCR (and OCR's character-level misreads) for PDFs like your
    ISO 27001:2013 file.
    """
    if fitz is None:
        logger.warning("[LOAD] PyMuPDF not installed — skipping Attempt 1.5. Run: pip install PyMuPDF")
        return []

    try:
        logger.info("[LOAD] Attempt 1.5: PyMuPDF (fitz) text extraction...")
        doc = fitz.open(file_path)
        logger.info("[LOAD] PyMuPDF reports %s pages", doc.page_count)
        lines: list[str] = []
        for page in doc:
            text = page.get_text("text") or ""
            lines.extend(text.split("\n"))
        doc.close()
        lines = [line for line in lines if line.strip()]
        if lines:
            logger.info("[LOAD]  PyMuPDF extracted %s lines", len(lines))
        return lines
    except (OSError, RuntimeError, ValueError, TypeError, KeyError, AttributeError) as e:
        logger.warning("[LOAD] PyMuPDF attempt failed: %s", e)
        return []


def _ocr_extract(file_path: str) -> list[str]:
    """
    Attempt 2 (last resort) — same OCR approach you already use
    (pdf2image + pytesseract), unchanged in method. Only reached when
    BOTH pdfplumber and PyMuPDF fail to produce usable text — i.e. the
    PDF is genuinely a scanned image with no real text layer.
    """
    if pytesseract is None or PDF_TO_IMAGE_CONVERTER is None:
        logger.exception("[LOAD] OCR dependencies missing")
        return []

    logger.info("[LOAD] Attempt 2: OCR extraction (pdf2image + pytesseract)...")
    try:
        logger.info("[LOAD] Converting PDF to images...")
        images = PDF_TO_IMAGE_CONVERTER(file_path, dpi=OCR_DPI)
        logger.info("[LOAD] Converted to %s images", len(images))
    except (OSError, RuntimeError, ValueError, TypeError):
        logger.exception("[LOAD] PDF-to-image conversion failed")
        return []

    all_lines: list[str] = []
    for i, image in enumerate(images, start=1):
        logger.info("[LOAD] OCR scanning page %s/%s...", i, len(images))
        try:
            text = pytesseract.image_to_string(image)
            page_lines = [line for line in text.split("\n") if line.strip()]
            all_lines.extend(page_lines)
            logger.info("[LOAD] Page %s: OCR extracted %s lines", i, len(page_lines))
        except (OSError, RuntimeError, ValueError, TypeError) as e:
            logger.warning("[LOAD] OCR failed on page %s: %s", i, e)

    logger.info("[LOAD]  OCR extraction complete: %s total lines", len(all_lines))
    return all_lines


def load_pdf_document(file_path: str) -> list:
    """
    Main entry point — call this instead of your current PDF-loading
    code. Returns a list of text chunks, same shape your pipeline
    already expects downstream (extract_framework_controls(chunks, ...)).

    Order: pdfplumber -> PyMuPDF -> OCR. Each step only runs if the
    previous one produced fewer than MIN_ACCEPTABLE_LINES usable lines.
    """
    logger.info("[LOAD] Loading document | ext=.pdf | path=%s", file_path)
    logger.info("[LOAD] Starting PDF extraction...")

    lines = _pdfplumber_extract(file_path)

    if len(lines) < MIN_ACCEPTABLE_LINES:
        logger.info(
            "[LOAD] pdfplumber yielded only %s usable line(s) — trying PyMuPDF before falling back to OCR",
            len(lines),
        )
        fitz_lines = _pymupdf_extract(file_path)
        if len(fitz_lines) >= MIN_ACCEPTABLE_LINES:
            logger.info("[LOAD] Using PyMuPDF result (%s lines) — OCR skipped entirely", len(fitz_lines))
            lines = fitz_lines
        else:
            logger.info(
                "[LOAD] PyMuPDF also yielded only %s line(s) — this looks like a genuinely scanned/image-only PDF, falling back to OCR",
                len(fitz_lines),
            )
            lines = _ocr_extract(file_path)

    chunks = _chunk_lines(lines)
    logger.info("[LOAD] Loaded %s lines into %s chunks", len(lines), len(chunks))
    return chunks
