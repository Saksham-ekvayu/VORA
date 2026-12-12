"""Document line/chunk loaders for PDF, DOCX, Excel, text, and JSON files."""

from __future__ import annotations

import json
import logging
import os
from pathlib import Path
from typing import Any

import pandas as pd
import pdf2image
import pypdf
import pytesseract
from docx import Document
from docx.table import Table
from docx.text.paragraph import Paragraph

logger = logging.getLogger(__name__)


def _append_lines(text_lines: list[str], text: str) -> bool:
    if not text or not text.strip():
        return False
    text_lines.extend(line.strip() for line in text.split("\n") if line.strip())
    return True


def _extract_pdf_page_text(
    pages: Any,
    text_lines: list[str],
    extractor: Any,
    label: str,
) -> bool:
    extracted = False
    for page_num, page in enumerate(pages, 1):
        try:
            if _append_lines(text_lines, extractor(page)):
                extracted = True
        except (OSError, RuntimeError, ValueError, TypeError, KeyError, AttributeError) as exc:
            logger.warning("[LOAD] Page %s %s failed: %s", page_num, label, exc)
    if extracted:
        logger.info("[LOAD]  %s extracted %s lines", label, len(text_lines))
    return extracted


def _extract_pdf_pymupdf_blocks(file_path: str, text_lines: list[str]) -> bool:
    doc = None
    try:
        import pymupdf  # pylint: disable=import-outside-toplevel

        doc = pymupdf.open(file_path)
    except ImportError:
        try:
            import fitz  # pylint: disable=import-outside-toplevel

            doc = fitz.open(file_path)
        except (OSError, RuntimeError, ValueError):
            return False
    except (OSError, RuntimeError):
        return False

    if not doc:
        return False

    try:
        logger.info("[LOAD] Attempt 1: PyMuPDF block text extraction (%s pages)...", doc.page_count)
        extracted = False
        for page_num in range(doc.page_count):
            try:
                page = doc.load_page(page_num)
                blocks = page.get_text("blocks")
                page_text = "\n".join(b[4].strip() for b in blocks if len(b) > 4 and b[4].strip())
                if _append_lines(text_lines, page_text):
                    extracted = True
            except (OSError, RuntimeError, ValueError, TypeError, KeyError) as exc:
                logger.warning("[LOAD] Page %s PyMuPDF block extraction failed: %s", page_num + 1, exc)
        if extracted:
            logger.info("[LOAD] PyMuPDF block extraction complete: %s total lines", len(text_lines))
        return extracted
    finally:
        doc.close()


def _extract_pdf_pages(file_path: str, text_lines: list[str], module_name: str) -> bool:
    module = __import__(module_name)
    if module_name == "pdfplumber":
        logger.info("[LOAD] Attempt 2: pdfplumber text extraction...")
        with module.open(file_path) as pdf:
            logger.info("[LOAD] PDF has %s pages", len(pdf.pages))
            return _extract_pdf_page_text(
                pdf.pages, text_lines, lambda page: page.extract_text(), "pdfplumber"
            )
    logger.info("[LOAD] Attempt 2.5: PyMuPDF (fitz) plain text extraction...")
    doc = module.open(file_path)
    try:
        logger.info("[LOAD] PyMuPDF reports %s pages", doc.page_count)
        return _extract_pdf_page_text(doc, text_lines, lambda page: page.get_text("text"), "PyMuPDF")
    finally:
        doc.close()


def _extract_pdf_ocr(file_path: str, text_lines: list[str]) -> bool:
    logger.info("[LOAD] Converting PDF to images...")
    images = pdf2image.convert_from_path(file_path, dpi=300)
    logger.info("[LOAD] Converted to %s images", len(images))
    if not images:
        logger.error("[LOAD]  pdf2image returned no images")
        return False
    extracted = False
    for page_num, image in enumerate(images, 1):
        try:
            logger.info("[LOAD] OCR scanning page %s/%s...", page_num, len(images))
            ocr_text = pytesseract.image_to_string(image, lang="eng")
            if _append_lines(text_lines, ocr_text):
                extracted = True
                logger.info("[LOAD] Page %s: OCR extracted %s lines", page_num, len(ocr_text.split(chr(10))))
        except (OSError, RuntimeError, ValueError, TypeError) as page_err:
            logger.warning("[LOAD] Page %s OCR failed: %s", page_num, page_err)
    if extracted:
        logger.info("[LOAD]  OCR extraction complete: %s total lines", len(text_lines))
    return extracted


def _extract_pdf_pypdf(file_path: str, text_lines: list[str]) -> bool:
    extracted = False
    with open(file_path, "rb") as f:
        try:
            reader = pypdf.PdfReader(f)
            logger.info("[LOAD] pypdf found %s pages", len(reader.pages))
            for page_num, page in enumerate(reader.pages, 1):
                try:
                    if _append_lines(text_lines, page.extract_text()):
                        extracted = True
                except (OSError, RuntimeError, ValueError, TypeError, KeyError) as e:
                    logger.warning("[LOAD] Page %s pypdf failed: %s", page_num, e)
            if extracted:
                logger.info("[LOAD]  pypdf extracted %s lines", len(text_lines))
        except (OSError, RuntimeError, ValueError, TypeError) as reader_err:
            logger.warning("[LOAD] pypdf reader failed: %s", reader_err)
    return extracted


def _load_pdf_lines(file_path: str) -> list[str]:
    text_lines: list[str] = []
    logger.info("[LOAD] Starting PDF extraction...")
    try:
        extracted = _extract_pdf_pymupdf_blocks(file_path, text_lines)
    except (OSError, RuntimeError, ValueError, TypeError, ImportError) as e:
        logger.warning("[LOAD] PyMuPDF block extraction failed: %s", e)
        extracted = False
    if not extracted:
        try:
            extracted = _extract_pdf_pages(file_path, text_lines, "pdfplumber")
        except (OSError, RuntimeError, ValueError, TypeError, ImportError) as e:
            logger.warning("[LOAD] pdfplumber failed: %s", e)
            extracted = False
    if not extracted:
        logger.info("[LOAD] Attempt 3: OCR extraction (pdf2image + pytesseract)...")
        try:
            extracted = _extract_pdf_ocr(file_path, text_lines)
        except ImportError:
            logger.exception("[LOAD]  OCR libraries not installed")
            logger.error("[LOAD] Install: pip install pdf2image pytesseract")
            logger.error("[LOAD] Also install: apt-get install tesseract-ocr poppler-utils")
            extracted = False
        except (OSError, RuntimeError, ValueError, TypeError):
            logger.exception("[LOAD]  OCR extraction failed")
            extracted = False
    if not extracted:
        logger.info("[LOAD] Attempt 4: pypdf text extraction...")
        try:
            _extract_pdf_pypdf(file_path, text_lines)
        except (OSError, RuntimeError, ValueError, TypeError, ImportError) as e:
            logger.warning("[LOAD] pypdf not available: %s", e)
    return text_lines


def _extract_docx_row_cells(row: Any) -> list[str]:
    cells_text = [cell.text.strip() for cell in row.cells if cell.text.strip()]
    if not cells_text:
        return []
    dedup_cells: list[str] = []
    for c in cells_text:
        if not dedup_cells or dedup_cells[-1] != c:
            dedup_cells.append(c)
    return dedup_cells


def _extract_docx_block_lines(block: Any, doc: Any) -> list[str]:
    if block.tag.endswith("p"):
        text = Paragraph(block, doc).text.strip()
        return [text] if text else []
    if block.tag.endswith(("tbl", "table")):
        rows = [_extract_docx_row_cells(row) for row in Table(block, doc).rows]
        return [" | ".join(dedup) for dedup in rows if dedup]
    return []


def _load_docx_lines(file_path: str) -> list[str]:
    try:
        doc = Document(file_path)
        lines: list[str] = []
        for block in doc.element.body:
            lines.extend(_extract_docx_block_lines(block, doc))
        return lines
    except (OSError, RuntimeError, ValueError, TypeError, KeyError, ImportError):
        logger.exception("[LOAD] Failed to load docx")
        return []


def _load_excel_lines(file_path: str) -> list[str]:
    try:
        xls = pd.ExcelFile(file_path)
        return [pd.read_excel(xls, sheet_name=sheet).to_string(index=False) for sheet in xls.sheet_names]
    except (OSError, RuntimeError, ValueError, TypeError, KeyError, ImportError):
        logger.exception("[LOAD] Failed to load excel")
        return []


def _load_text_lines(file_path: str) -> list[str]:
    try:
        with open(file_path, "r", encoding="utf-8") as f:
            return [line.strip() for line in f if line.strip()]
    except (OSError, ValueError):
        logger.exception("[LOAD] Failed to load text file")
        return []


def _load_json_lines(file_path: str) -> list[str]:
    try:
        with open(file_path, "r", encoding="utf-8") as f:
            data = json.load(f)
            if isinstance(data, (dict, list)):
                formatted = json.dumps(data, indent=2)
                return [line.strip() for line in formatted.splitlines() if line.strip()]
            return [str(data)]
    except (OSError, ValueError, TypeError):
        logger.exception("[LOAD] Failed to load json file")
        return []


def _load_document_lines(file_path: str, ext: str) -> list[str]:
    if ext == ".pdf":
        return _load_pdf_lines(file_path)
    if ext == ".docx":
        return _load_docx_lines(file_path)
    if ext in [".xls", ".xlsx"]:
        return _load_excel_lines(file_path)
    if ext in [".txt", ".csv"]:
        return _load_text_lines(file_path)
    if ext == ".json":
        return _load_json_lines(file_path)
    logger.error("[LOAD] Unsupported file type: %s", ext)
    return []


def _chunk_lines(text_lines: list[str], chunk_size: int) -> list[str]:
    chunks: list[str] = []
    current = ""
    for line in text_lines:
        if len(current) + len(line) <= chunk_size:
            current += " " + line
        else:
            if current.strip():
                chunks.append(current.strip())
            current = line
    if current.strip():
        chunks.append(current.strip())
    return chunks


def load_document_chunks(file_path: str, chunk_size: int = 4000) -> list[str]:
    """Load document from file and chunk it for processing"""
    try:
        if not file_path or not os.path.exists(file_path):
            logger.error("[LOAD] File not found: %s", file_path)
            return []
        ext = Path(file_path).suffix.lower()
        logger.debug("[LOAD] Loading document | ext=%s | path=%s", ext, file_path)
        if ext not in [".pdf", ".docx", ".xls", ".xlsx", ".txt", ".csv", ".json"]:
            logger.error("[LOAD] Unsupported file type: %s", ext)
            return []
        try:
            text_lines = _load_document_lines(file_path, ext)
        except (OSError, RuntimeError, ValueError, TypeError, LookupError):
            logger.exception("[LOAD] Failed to load document")
            return []
        if not text_lines:
            logger.warning("[LOAD] No text extracted from %s", file_path)
            return []
        chunks = _chunk_lines(text_lines, chunk_size)
        logger.debug("[LOAD] Loaded %s lines into %s chunks", len(text_lines), len(chunks))
        return chunks
    except (OSError, RuntimeError, ValueError, TypeError, LookupError):
        logger.exception("[LOAD] Failed to load document")
        return []
