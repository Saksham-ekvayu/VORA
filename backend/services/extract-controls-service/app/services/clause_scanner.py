"""Deterministic document clause-tree scanning and title cleanup utilities."""

from __future__ import annotations

import logging
import re
from typing import TypedDict

logger = logging.getLogger(__name__)


def split_id(ctrl_id: str) -> list:
    """Split an ID like 'A.5.1.1' or 'B-12-3' into parts by '.' or '-'."""
    return [p for p in re.split(r"[.\-]", str(ctrl_id).strip()) if p != ""]


def natural_sort_key(ctrl_id: str):
    """
    Sort key that orders hierarchical IDs the way a human expects
    (A.6.1.1, A.6.1.2, A.6.1.3, A.6.1.4, ... A.6.2.1, ...) instead of the
    accidental insertion order they were produced/merged in.

    Purely structural — splits on '.'/'-' and treats numeric parts as
    numbers (so "10" sorts after "9", not between "1" and "2") and
    non-numeric parts as text. No framework/version/ID is hardcoded here;
    this works identically for "A.5.1", "4.2.1", or any other scheme.

    This is a COSMETIC fix only — it changes the ORDER controls are
    logged/grouped in, never which controls are extracted or dropped.
    """
    parts = split_id(ctrl_id)
    key = []
    for p in parts:
        if p.isdigit():
            key.append((0, int(p), ""))
        else:
            key.append((1, 0, p.upper()))
    return key


# ---------------------------------------------------------------------------
# DETERMINISTIC CLAUSE ANCHOR SAFETY NET (#8)
#
# Automatically recovers leaf clauses that LLM missed due to OCR noise or
# long-list context omission in numbered-clause standards (ISO 9001, 14001, etc.).
# Additive only — never removes or overwrites existing LLM extracted controls.
# ---------------------------------------------------------------------------

_COPYRIGHT_TEXT_RE = re.compile(r"©[^\n©]{0,80}?rights\s+reserved", re.IGNORECASE)
_ISO_FURNITURE_RE = re.compile(
    r"\bISO(?:/[A-Z]+)*\s+\d{3,6}(?::\d{4})?\s*\((?:E(?:/F)?|F)\)",
    re.IGNORECASE,
)

_ANCHOR_RE = re.compile(r"(?<![\w.\-/(])(?P<id>\d{1,2}(?:\.\d{1,2}){0,4})[\.\):]?[ \t\n]*(?=[A-Z])")

_XREF_WORDS = (
    "in|see|of|to|and|or|with|by|from|under|per|clause|clauses|subclause|subclauses|section|"
    "sections|paragraph|note|notes|figure|table|annex|item|step|no|iso|iec|through|at|on|for|"
    "the|a|an|than|is|are|as"
)
_XREF_PREV_RE = re.compile(rf"(?:^|[\s(,;:])(?:{_XREF_WORDS})[ \t]*$", re.IGNORECASE)

_TOC_LEADER_RE = re.compile(r"(?:\.[ \t]*){3,}|\u2026")
_TERMINATOR_RE = re.compile(
    r"(?:^|\n)[ \t]*(?:Annex[ \t]+[A-Z]\b[^\n]{0,100}|Bibliography[ \t]*(?=\n|$))"
    r"|\bAnnex[ \t]+[A-Z][ \t]*\((?:informative|normative)\)",
    re.IGNORECASE,
)
_SENTENCE_OPENERS = (
    "The",
    "Top",
    "When",
    "Where",
    "If",
    "In",
    "A",
    "An",
    "Person",
    "Persons",
    "Documented",
    "Organization",
    "Organizations",
    "Each",
    "All",
    "This",
    "For",
    "To",
)

MAX_FILL_RATIO = 1.5


def _strip_furniture(text: str) -> str:
    text = text.replace("\r", "")
    text = _strip_copyright_notices(text)
    return _ISO_FURNITURE_RE.sub(" ", text)


def _strip_copyright_notices(text: str) -> str:
    matches = list(_COPYRIGHT_TEXT_RE.finditer(text))
    if not matches:
        return text
    pieces = []
    cursor = 0
    for match in matches:
        start = _copyright_prefix_start(text, match.start())
        pieces.append(text[cursor:start])
        pieces.append(" ")
        cursor = _copyright_suffix_end(text, match.end())
    pieces.append(text[cursor:])
    return "".join(pieces)


def _copyright_prefix_start(text: str, start: int) -> int:
    index = start
    while index and text[index - 1] in " \t":
        index -= 1
    digit_end = index
    while index and text[index - 1].isdecimal():
        index -= 1
    if not 1 <= digit_end - index <= 3:
        return start
    if index and (text[index - 1].isalnum() or text[index - 1] == "_"):
        return start
    return index


def _copyright_suffix_end(text: str, start: int) -> int:
    index = start
    while index < len(text) and text[index] in " \t":
        index += 1
    digit_start = index
    while index < len(text) and text[index].isdecimal():
        index += 1
    digit_count = index - digit_start
    if not 1 <= digit_count <= 3:
        return start
    if index < len(text) and (text[index].isdecimal() or text[index] == "."):
        return start
    while index < len(text) and text[index] in " \t":
        index += 1
    return index if index == len(text) or text[index] == "\n" else start


def _key(cid: str) -> tuple:
    return tuple(int(p) for p in cid.split("."))


def _clean_title(raw: str) -> str:
    t = re.sub(r"^\s*\d{1,2}(?:\.\d{1,2})*\s*", "", raw.strip())
    t = _rstrip_title_separators(t)
    t = _remove_trailing_number_groups(t)
    t = _remove_trailing_section_number(t)
    return t.strip(" .:;,-\u2013")


def _rstrip_title_separators(value: str) -> str:
    end = len(value)
    while end and (value[end - 1].isspace() or value[end - 1] in ".\u2026_|-"):
        end -= 1
    return value[:end]


def _remove_trailing_number_groups(value: str) -> str:
    end = len(value)
    while end:
        digit_start = end
        while digit_start and value[digit_start - 1].isdecimal():
            digit_start -= 1
        digit_count = end - digit_start
        if not 1 <= digit_count <= 3:
            break
        group_start = digit_start
        while group_start and value[group_start - 1] in " \t":
            group_start -= 1
        if group_start == digit_start:
            break
        end = group_start
    return value[:end]


def _remove_trailing_section_number(value: str) -> str:
    end = len(value)
    while end and value[end - 1].isspace():
        end -= 1
    digit_start = end
    while digit_start and value[digit_start - 1].isdecimal():
        digit_start -= 1
    if not 1 <= end - digit_start <= 2:
        return value
    separator_start = digit_start
    while separator_start and (value[separator_start - 1].isspace() or value[separator_start - 1] in ".-:"):
        separator_start -= 1
    return value[:separator_start] if separator_start < digit_start else value


def parse_deployment_point(line: str) -> tuple[str, str] | None:
    match = re.match(r"^(DP-\d{3,4})", line, re.IGNORECASE)
    if not match:
        return None
    remainder = line[match.end() :]
    separator_length = 0
    while separator_length < len(remainder) and (
        remainder[separator_length].isspace() or remainder[separator_length] in ":|-"
    ):
        separator_length += 1
    if separator_length == 0:
        return None
    return match.group(1).upper(), remainder[separator_length:].strip()


def _split_title(rest: str) -> str:
    rest = rest.strip()
    if not rest:
        return ""
    if "\n" in rest:
        first_line, after = rest.split("\n", 1)
        nxt = after.split("\n", 1)[0].strip() if "\n" in after else after.strip()
        if nxt and nxt[0].islower() and len(first_line.split()) > 10:
            return ""
        rest = first_line
    else:
        opener_at = _find_sentence_opener(rest[:140])
        if opener_at is not None:
            rest = rest[:opener_at]
        rest = rest[:110]
    rest = _clean_title(rest)
    if not rest:
        return ""
    if len(rest.split()) > 15:
        return ""
    return rest


def _find_sentence_opener(text: str) -> int | None:
    for index, char in enumerate(text):
        if char.isspace() and _has_sentence_opener_after(text, index + 1):
            return index
    return None


def _has_sentence_opener_after(text: str, start: int) -> bool:
    return any(_matches_sentence_opener(text, start, opener) for opener in _SENTENCE_OPENERS)


def _matches_sentence_opener(text: str, start: int, opener: str) -> bool:
    if not text.startswith(opener, start):
        return False
    next_index = _skip_whitespace(text, start + len(opener))
    return next_index > start + len(opener) and _has_lowercase_letter(text, next_index)


def _skip_whitespace(text: str, index: int) -> int:
    while index < len(text) and text[index].isspace():
        index += 1
    return index


def _has_lowercase_letter(text: str, index: int) -> bool:
    return index < len(text) and "a" <= text[index] <= "z"


def _longest_increasing_chain(cands: list) -> list:
    n = len(cands)
    if not n:
        return []
    best, prev = [1] * n, [-1] * n
    for i in range(n):
        for j in range(i):
            if cands[j]["key"] < cands[i]["key"] and best[j] + 1 >= best[i]:
                best[i], prev[i] = best[j] + 1, j
    end = max(range(n), key=lambda i: (best[i], i))
    chain = []
    while end != -1:
        chain.append(cands[end])
        end = prev[end]
    return chain[::-1]


class ClauseNode(TypedDict, total=False):
    id: str
    key: tuple[int, ...]
    start: int
    body: int
    rest: str
    toc: bool
    title: str
    has_child: bool
    end: int
    span: str


def scan_clause_tree(text: str) -> dict:
    text = _strip_furniture(text)
    raw = _collect_clause_anchors(text)
    _populate_clause_rest(text, raw)
    body = [clause for clause in raw if not clause.get("toc")]
    chain: list[ClauseNode] = _longest_increasing_chain(body)
    _populate_clause_titles(chain)
    _populate_clause_spans(text, chain)
    top_titles = _collect_top_titles(chain, raw)
    return {"text": text, "chain": chain, "top_titles": top_titles}


def _collect_clause_anchors(text: str) -> list[ClauseNode]:
    raw: list[ClauseNode] = []
    for m in _ANCHOR_RE.finditer(text):
        line_start = text.rfind("\n", 0, m.start()) + 1
        at_line_start = not text[line_start : m.start()].strip()
        if not at_line_start and _XREF_PREV_RE.search(text[max(0, m.start() - 25) : m.start()]):
            continue
        raw.append({"id": m.group("id"), "key": _key(m.group("id")), "start": m.start(), "body": m.end()})
    return raw


def _populate_clause_rest(text: str, clauses: list[ClauseNode]) -> None:
    for index, clause in enumerate(clauses):
        next_start = clauses[index + 1]["start"] if index + 1 < len(clauses) else len(text)
        clause["rest"] = text[clause["body"] : min(next_start, clause["body"] + 400)]
        first_line = clause["rest"].split("\n", 1)[0]
        toc_text = first_line if "\n" in clause["rest"] else clause["rest"][:160]
        clause["toc"] = bool(_TOC_LEADER_RE.search(toc_text))


def _populate_clause_titles(chain: list[ClauseNode]) -> None:
    ids = {clause["id"] for clause in chain}
    for clause in chain:
        clause["title"] = _split_title(clause["rest"])
        clause["has_child"] = any(
            other != clause["id"] and other.startswith(clause["id"] + ".") for other in ids
        )


def _populate_clause_spans(text: str, chain: list[ClauseNode]) -> None:
    for index, clause in enumerate(chain):
        end = chain[index + 1]["start"] if index + 1 < len(chain) else len(text)
        if index + 1 == len(chain):
            terminator = _TERMINATOR_RE.search(text, clause["body"])
            if terminator:
                end = terminator.start()
        clause["end"] = end
        clause["span"] = text[clause["body"] : end]


def _collect_top_titles(chain: list[ClauseNode], raw: list[ClauseNode]) -> dict[int, str]:
    top_titles: dict[int, str] = {}
    for clause in chain:
        if len(clause["key"]) == 1 and clause["title"]:
            top_titles.setdefault(clause["key"][0], clause["title"])
    chain_ids = {id(clause) for clause in chain}
    max_top = max((clause["key"][0] for clause in chain), default=0)
    for clause in raw:
        if id(clause) in chain_ids or len(clause["key"]) != 1:
            continue
        top = clause["key"][0]
        if top > max_top or top in top_titles:
            continue
        title = _split_title(clause.get("rest", ""))
        if title:
            top_titles[top] = title
    return top_titles


def _description_from_span(c: ClauseNode, top_titles: dict[int, str] | None = None) -> str:
    span = c["span"]
    if top_titles:
        alt = "|".join(re.escape(t) for t in top_titles.values() if t)
        if alt:
            span = re.sub(rf"(?<=[.;:])\s+(?:{alt})\s*$", "", span.rstrip(), flags=re.IGNORECASE)
    if c["title"]:
        span = span.split("\n", 1)[1] if "\n" in span else span[len(c["title"]) :]
    m = re.search(r"(?:^|\s)(NOTE)(?=[\s\d:])", span)
    if m:
        span = span[: m.start(1)]
    span = re.sub(r"([a-z])-[ \t]*\n[ \t]*([a-z])", r"\1\2", span)
    span = re.sub(r"\s+", " ", span).strip()
    span = _remove_trailing_number_groups(span)
    return span[:4000]


def drop_ids_not_in_document_body(text: str, controls: list) -> list:
    """Drop numeric IDs that are not real headings in the document body
    (e.g. ISO 14001 clause numbers copied from an Annex cross-reference table)."""
    numeric_re = re.compile(r"\d{1,2}(?:\.\d{1,2}){0,4}")
    numeric = [
        c
        for c in controls
        if isinstance(c, dict) and numeric_re.fullmatch(str(c.get("Control_id", "")).strip())
    ]
    if not numeric:
        return controls

    try:
        chain_ids = {c["id"] for c in scan_clause_tree(text)["chain"]}
    except (ValueError, TypeError, KeyError, IndexError, RuntimeError):
        logger.exception("[BODY-CHECK] heading scan failed - skipped")
        return controls

    if len(chain_ids) < 10:
        logger.info("[BODY-CHECK] only %s body headings detected - skipped", len(chain_ids))
        return controls

    unverified = [
        str(c["Control_id"]).strip() for c in numeric if str(c["Control_id"]).strip() not in chain_ids
    ]
    if not unverified:
        logger.info("[BODY-CHECK] every numeric control ID is confirmed in the document body")
        return controls

    confirmed_ratio = 1 - len(unverified) / len(numeric)
    if confirmed_ratio < 0.70:
        logger.warning(
            "[BODY-CHECK] only %.0f%% confirmed - scan unreliable, NOT dropping anything",
            confirmed_ratio * 100,
        )
        return controls

    drop = set(unverified)
    kept = [c for c in controls if not (isinstance(c, dict) and str(c.get("Control_id", "")).strip() in drop)]
    logger.warning(
        "[BODY-CHECK] dropped %s ID(s) not in document body: %s",
        len(drop),
        sorted(drop, key=natural_sort_key),
    )
    return kept


def fill_missing_clause_controls(text: str, controls: list, *, override_section_names: bool = True) -> list:
    """Additive safety net for numbered-clause standards. Recovers leaf clauses skipped by LLM."""
    if not controls:
        return controls

    existing = _existing_control_ids(controls)
    tops = _top_level_control_numbers(existing)
    if not tops:
        logger.info("[CLAUSE-FILL] no numeric control IDs in LLM result - skipped")
        return controls
    lo, hi = tops[0], tops[-1]

    tree = scan_clause_tree(text)
    chain, top_titles = tree["chain"], tree["top_titles"]
    by_id = {c["id"]: c for c in chain}
    logger.info(
        "[CLAUSE-FILL] headings detected=%s | LLM controls=%s | requirement sections in LLM result=%s..%s",
        len(chain),
        len(existing),
        lo,
        hi,
    )

    new_items = _missing_clause_items(chain, existing, (lo, hi), by_id, top_titles)

    if len(new_items) > max(50, int(MAX_FILL_RATIO * len(existing))):
        logger.warning(
            "[CLAUSE-FILL] %s 'missing' clauses vs %s extracted - heading scan looks unreliable for this document, NOT applying",
            len(new_items),
            len(existing),
        )
        return controls

    if new_items:
        logger.info(
            "[CLAUSE-FILL] recovered %s clause(s) the LLM skipped: %s",
            len(new_items),
            [i["Control_id"] for i in new_items],
        )
    else:
        logger.info("[CLAUSE-FILL] nothing missing - LLM result is complete")

    result = list(controls) + new_items

    if override_section_names:
        _override_clause_section_names(result, top_titles)
    return result


def _existing_control_ids(controls: list) -> set[str]:
    return {str(control.get("Control_id", "")).strip() for control in controls if isinstance(control, dict)}


def _top_level_control_numbers(control_ids: set[str]) -> list[int]:
    pattern = re.compile(r"\d{1,2}(?:\.\d{1,2}){0,4}")
    return sorted({int(cid.split(".")[0]) for cid in control_ids if pattern.fullmatch(cid)})


def _parent_clause_title(cid: str, clauses_by_id: dict, top_titles: dict[int, str]) -> str:
    parts = cid.split(".")
    while len(parts) > 1:
        parts.pop()
        parent = clauses_by_id.get(".".join(parts))
        if parent and parent["title"]:
            return parent["title"]
    return top_titles.get(int(parts[0]), "")


def _missing_clause_items(
    chain: list[ClauseNode],
    existing: set[str],
    top_level_range: tuple[int, int],
    clauses_by_id: dict,
    top_titles: dict[int, str],
) -> list[dict]:
    low_top, high_top = top_level_range
    missing = []
    for clause in chain:
        cid = clause["id"]
        if clause["has_child"] or cid in existing or len(clause["key"]) < 2:
            continue
        if not low_top <= clause["key"][0] <= high_top:
            continue
        description = _description_from_span(clause, top_titles)
        if not description or len(description) < 5:
            title = clause["title"] or cid
            description = f"The organization shall fulfill all requirements under {title}."
        missing.append(
            {
                "Control_id": cid,
                "Control_name": clause["title"]
                or _parent_clause_title(cid, clauses_by_id, top_titles)
                or cid,
                "Control_type": "",
                "Control_description": description,
                "Section_name": top_titles.get(clause["key"][0], ""),
                "Deployment_points": "",
            }
        )
    return missing


def _override_clause_section_names(controls: list, top_titles: dict[int, str]) -> None:
    if not top_titles:
        return
    pattern = re.compile(r"\d{1,2}(?:\.\d{1,2}){0,4}")
    for control in controls:
        cid = str(control.get("Control_id", "")).strip()
        if not pattern.fullmatch(cid):
            continue
        title = top_titles.get(int(cid.split(".", maxsplit=1)[0]))
        if title:
            control["Section_name"] = title
