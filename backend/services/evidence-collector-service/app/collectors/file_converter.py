"""Turn any collected file into something the AI extraction can read.

The extraction service (extract-controls-service) reads pdf, docx, xls, xlsx,
txt, csv and json. Everything else is converted here, next to the collected
copy in the uploads folder, into a UTF-8 ``.txt`` file:

- text-based files (.log, .md, .xml, .yaml, .conf, .html, scripts, ... and any
  file whose content is readable text, whatever its extension)
- PowerPoint (.pptx) - slide text, tables and notes
- old Word (.doc) - text from the Word 97-2003 binary format
- images (.png, .jpg, .tiff, ...) - text via OCR (Tesseract)

Binary files that contain no usable text (.zip, .exe, ...) are skipped.
The original file is never modified.
"""

import logging
import struct
from pathlib import Path

import olefile
import pytesseract
from PIL import Image
from pptx import Presentation

logger = logging.getLogger(__name__)

# Read directly by the AI extraction service - sent unchanged
NATIVE_EXTENSIONS = {"pdf", "docx", "xls", "xlsx", "txt", "csv", "json"}
IMAGE_EXTENSIONS = {"png", "jpg", "jpeg", "tif", "tiff", "bmp", "gif", "webp"}

_TEXT_SNIFF_BYTES = 64 * 1024


def prepare_for_extraction(file_path: str) -> tuple[str | None, str]:
    """Return (path to hand to AI extraction, note for the log).

    The path is None when the file has no usable text and must be skipped.
    """
    path = Path(file_path)
    ext = path.suffix.lower().lstrip(".")

    if ext in NATIVE_EXTENSIONS:
        return str(path), ""

    text: str | None
    try:
        if ext == "pptx":
            text, kind = _pptx_text(path), "PowerPoint"
        elif ext == "doc":
            text, kind = _doc_text(path), "Word 97-2003"
        elif ext in IMAGE_EXTENSIONS:
            text, kind = _image_text(path), "image (OCR)"
        else:
            text, kind = _plain_text(path), f".{ext or 'no-extension'} text"
    except (OSError, RuntimeError, ValueError, TypeError, struct.error, KeyError) as e:
        logger.exception("Could not read %s", path)
        return None, f"could not read .{ext} file: {e}"

    if text is None:
        return None, f".{ext or 'no-extension'} is a binary file with no readable text"
    if not text.strip():
        return None, f"no text found in {kind} file"

    converted = path.with_name(path.name + ".txt")
    converted.write_text(text, encoding="utf-8")
    return str(converted), f"converted {kind} file to text for AI extraction ({len(text)} chars)"


def _plain_text(path: Path) -> str | None:
    """Content as text, or None if the file is binary."""
    data = path.read_bytes()
    head = data[:_TEXT_SNIFF_BYTES]
    if head.startswith((b"\xff\xfe", b"\xfe\xff")):  # UTF-16 with byte-order mark
        text = data.decode("utf-16", errors="replace")
    elif b"\x00" in head:
        return None
    else:
        try:
            text = data.decode("utf-8-sig")
        except UnicodeDecodeError:
            text = data.decode("latin-1")  # never fails; checked for printability below
    # Mostly control characters -> binary data that happened to decode
    printable = sum(ch.isprintable() or ch in "\r\n\t" for ch in text[:_TEXT_SNIFF_BYTES])
    if text and printable / min(len(text), _TEXT_SNIFF_BYTES) < 0.85:
        return None
    return text


def _extract_shape_lines(shape) -> list[str]:
    lines: list[str] = []
    if shape.has_text_frame:
        lines.extend(p.text for p in shape.text_frame.paragraphs if p.text.strip())
    if getattr(shape, "has_table", False) and shape.has_table:
        for row in shape.table.rows:
            cells = [c.text.strip() for c in row.cells if c.text.strip()]
            if cells:
                lines.append(" | ".join(cells))
    return lines


def _extract_slide_lines(number: int, slide) -> list[str]:
    lines = [f"--- Slide {number} ---"]
    for shape in slide.shapes:
        lines.extend(_extract_shape_lines(shape))
    if slide.has_notes_slide and slide.notes_slide.notes_text_frame.text.strip():
        lines.append("Notes: " + slide.notes_slide.notes_text_frame.text.strip())
    return lines


def _pptx_text(path: Path) -> str:
    lines: list[str] = []
    for number, slide in enumerate(Presentation(str(path)).slides, start=1):
        lines.extend(_extract_slide_lines(number, slide))
    return "\n".join(lines)


def _doc_text(path: Path) -> str:
    """Text of a Word 97-2003 .doc, read from its piece table (MS-DOC format)."""
    with olefile.OleFileIO(str(path)) as ole:
        word = ole.openstream("WordDocument").read()
        flags = struct.unpack_from("<H", word, 0x000A)[0]
        table = ole.openstream("1Table" if flags & 0x0200 else "0Table").read()

    return _decode_word_document(word, table)


def _decode_word_document(word: bytes, table: bytes) -> str:
    fc_clx, lcb_clx = struct.unpack_from("<II", word, 0x01A2)
    clx = table[fc_clx : fc_clx + lcb_clx]
    piece_table, piece_count = _read_word_piece_table(clx)
    cps = struct.unpack_from(f"<{piece_count + 1}I", piece_table, 0)
    parts = _decode_word_pieces(word, piece_table, piece_count, cps)
    return _clean_word_text("".join(parts))


def _read_word_piece_table(clx: bytes) -> tuple[bytes, int]:
    pos = 0
    while pos < len(clx) and clx[pos] == 0x01:  # skip Prc (formatting) entries
        pos += 3 + struct.unpack_from("<H", clx, pos + 1)[0]
    if pos >= len(clx) or clx[pos] != 0x02:
        raise ValueError("no text piece table found")
    lcb = struct.unpack_from("<I", clx, pos + 1)[0]
    plc = clx[pos + 5 : pos + 5 + lcb]
    return plc, (lcb - 4) // 12


def _decode_word_pieces(word: bytes, piece_table: bytes, piece_count: int, cps: tuple[int, ...]) -> list[str]:
    parts: list[str] = []
    for index in range(piece_count):
        fc = struct.unpack_from("<I", piece_table, (piece_count + 1) * 4 + index * 8 + 2)[0]
        chars = cps[index + 1] - cps[index]
        if fc & 0x40000000:  # 8-bit (cp1252) text
            start = (fc & ~0x40000000) // 2
            parts.append(word[start : start + chars].decode("cp1252", errors="replace"))
        else:  # UTF-16 text
            parts.append(word[fc : fc + 2 * chars].decode("utf-16-le", errors="replace"))
    return parts


def _clean_word_text(text: str) -> str:
    # Word control characters: paragraph/cell/row marks -> newlines, drop the rest
    text = text.replace("\r", "\n").replace("\x07", "\t").replace("\x0b", "\n").replace("\x0c", "\n")
    return "".join(ch for ch in text if ch.isprintable() or ch in "\n\t")


def _image_text(path: Path) -> str:
    with Image.open(path) as image:
        return str(pytesseract.image_to_string(image))
