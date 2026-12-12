"""Post-extraction structural validation, safety nets, and section-tree builder."""

from __future__ import annotations

import logging
import re
from collections import defaultdict
from typing import Any

from app.services.clause_scanner import natural_sort_key, parse_deployment_point, split_id
from app.services.control_merger import clean_section_name

logger = logging.getLogger(__name__)

_OBJECTIVE_LEAD_RE = re.compile(
    r"^\s*(objective\s*:|to\s+(provide|establish|manage|ensure|maintain|prevent|achieve|support|reduce|control))",
    re.IGNORECASE,
)
_CONTROL_VERB_RE = re.compile(r"\b(shall|must|should|shal!|shali|shail)\b|\bshal\b", re.IGNORECASE)


def _looks_like_objective_only(desc: str) -> bool:
    """
    Heuristic, version-agnostic safety net.

    Catches cases where the LLM mistakenly extracted a category/objective
    heading (pure purpose statement, e.g. "Objective: To provide management
    direction...") as if it were an actual control. Real controls are
    requirement statements and almost always contain a modal verb like
    "shall"/"must"/"should". Objective text describes intent/purpose and
    typically does not.

    HOWEVER: If the text contains BOTH objective language AND control language
    (shall/must/should), it's a real control. Accept it.

    Makes no reference to any specific framework/version/ID — only looks at
    the shape of the text itself.
    """
    if not desc:
        return False
    d = desc.strip()

    has_control_verb = _CONTROL_VERB_RE.search(d)
    if has_control_verb:
        return False

    return bool(_OBJECTIVE_LEAD_RE.match(d) and not has_control_verb)


def drop_objective_only_controls(controls: list) -> list:
    """
    Structural safety net #1 (content-based, depth-agnostic, framework-agnostic).

    THIS is the primary signal for telling a heading/category apart from an
    actual control — not the ID's depth, and not proximity to a label word
    in scrambled text. Removes any extracted item whose description is
    purely an objective/purpose statement (see _looks_like_objective_only)
    rather than an enforceable requirement.

    Examples this generalizes across:
      - ISO 27001 (older editions): "A.5.1" carries only "Objective: ..."
        text -> dropped. "A.5.1.1" carries "Control: ... shall ..." -> kept.
      - Any numeric-clause standard where a heading has no requirement text
        of its own -> dropped by the same rule, regardless of its depth.
    """
    kept, dropped = [], []
    for c in controls:
        if not isinstance(c, dict):
            kept.append(c)
            continue
        desc = str(c.get("Control_description", ""))
        if _looks_like_objective_only(desc):
            dropped.append(str(c.get("Control_id", "")))
            continue
        kept.append(c)

    if dropped:
        logger.info(
            "[EXTRACT] Objective-only safety net dropped %s category/heading IDs (objective/purpose text, not a control): %s",
            len(dropped),
            dropped,
        )
    return kept


def drop_parent_prefix_duplicates(controls: list) -> list:
    """
    Structural safety net #2 (version-agnostic, works for ANY numbering scheme).

    In hierarchical IDs (4, 4.1, 4.2, 4.2.1 ... or A.5, A.5.1, A.5.1.1 ...),
    if ID X is a STRICT PREFIX of another extracted ID Y (i.e. Y == X + "."
    + something), then X is by definition an ancestor/heading node — never
    a real leaf control — no matter what framework/version/edition it came
    from, and no matter its own depth.

    This also catches cases where OCR/LLM mis-attaches a child control's
    real text to its parent's shorter ID, when the description-based
    filter above can't catch it (because the description itself is genuine
    control language).
    """
    ids = {
        str(c.get("Control_id", "")).strip() for c in controls if isinstance(c, dict) and c.get("Control_id")
    }

    def has_child(cid: str) -> bool:
        prefix = cid + "."
        return any(other != cid and other.startswith(prefix) for other in ids)

    kept, dropped = [], []
    for c in controls:
        if not isinstance(c, dict):
            kept.append(c)
            continue
        cid = str(c.get("Control_id", "")).strip()
        if cid and has_child(cid):
            dropped.append(cid)
            continue
        kept.append(c)

    if dropped:
        logger.info(
            "[EXTRACT] Prefix-parent safety net dropped %s ancestor/category IDs (children exist under them): %s",
            len(dropped),
            dropped,
        )
    return kept


def _flattened_category_groups(controls: list) -> defaultdict:
    groups = defaultdict(list)
    for control in controls:
        if not isinstance(control, dict):
            continue
        control_id = str(control.get("Control_id", "")).strip()
        parts = split_id(control_id)
        if len(parts) == 3 and parts[0] and parts[0].isalpha():
            groups[f"{parts[0]}.{parts[1]}".upper()].append(control)
    return groups


def _is_flattened_category_group(prefix: str, group: list) -> bool:
    if len(group) < 2:
        return False
    if any(_looks_like_objective_only(str(control.get("Control_description", ""))) for control in group):
        return False

    first_id = str(group[0].get("Control_id", "")).strip()
    anchor_parts = split_id(first_id)
    if len(anchor_parts) != 3 or anchor_parts[2] != "1":
        return False

    anchor_prefix = f"{anchor_parts[0]}.{anchor_parts[1]}".upper()
    return anchor_prefix == prefix and first_id.upper() == f"{prefix}.{anchor_parts[2]}".upper()


def _repair_flattened_category_group(prefix: str, group: list) -> None:
    for index, control in enumerate(group, start=1):
        old_id = control.get("Control_id")
        new_id = f"{prefix}.{index}"
        if old_id == new_id:
            continue
        logger.info("[EXTRACT] Repairing flattened ID: %s → %s", old_id, new_id)
        control["Control_id"] = new_id


def fix_flattened_category_ids(controls: list) -> list:
    """
    Structural safety net #3 (version-agnostic).

    Detects and repairs the OCR/LLM failure mode where a category heading's
    OWN id (e.g. "A.5.1") gets reused and incremented as if it were the
    control id for the controls listed under it — producing "A.5.1", "A.5.2"
    instead of the correct "A.5.1.1", "A.5.1.2".

    No framework name, version, or literal ID is referenced anywhere in this
    logic — it operates purely on ID depth (part count) and prefix matching,
    so it generalizes to any hierarchical numbering scheme.
    """
    for prefix, group in _flattened_category_groups(controls).items():
        if _is_flattened_category_group(prefix, group):
            _repair_flattened_category_group(prefix, group)

    return controls


def flag_singleton_fabricated_children(controls: list) -> list:
    """
    Structural safety net #4 (version-agnostic, LOG-ONLY — does not modify data).

    Targets the failure mode where the model sees one sibling in a numbered
    family that genuinely needs fabricated child IDs and then WRONGLY
    copies that same pattern onto neighboring siblings that actually had
    their own complete text.

    LOG-ONLY by design: this is a heuristic, not a certainty, so it must
    never delete or rewrite a control on its own — only flag it for a
    human to spot-check.
    """
    ids = {
        str(c.get("Control_id", "")).strip() for c in controls if isinstance(c, dict) and c.get("Control_id")
    }

    by_parent = defaultdict(list)
    for cid in ids:
        parts = split_id(cid)
        if len(parts) >= 2:
            parent = ".".join(parts[:-1])
            by_parent[parent].append(cid)

    suspicious = []
    for parent, children in by_parent.items():
        if len(children) == 1 and parent not in ids:
            only_child = children[0]
            if only_child.endswith(".1"):
                suspicious.append(only_child)

    if suspicious:
        logger.warning(
            "[EXTRACT] POSSIBLE MISCLASSIFICATION — %s control(s) look like they may be a fabricated lone '.1' child of a parent that should have been a leaf control itself (pattern copied from a neighboring sibling that genuinely needed children): %s. This is a heuristic, not a certainty — spot-check these IDs against the source document.",
            len(suspicious),
            sorted(suspicious),
        )
    return controls


def drop_ids_with_whitespace(controls: list) -> list:
    """
    Structural safety net #7 (deterministic, shape-based, framework-agnostic).

    A genuine Control_id — numeric clause style ("9.1.2") OR letter-prefixed
    Annex style ("A.5.1.1") — is always ONE contiguous token, never
    containing a space. IDs with whitespace (e.g. "ISO 10002",
    "ISO/TR 10013") are not real clause/control IDs — they are citations
    to OTHER standards pulled from a Bibliography/Annex B reference list,
    which the LLM can misread as a control because it's followed by
    description-like prose. Pure shape check — never touches a real ID
    in any document/version.
    """
    kept, dropped = [], []
    for c in controls:
        if not isinstance(c, dict):
            kept.append(c)
            continue
        cid = str(c.get("Control_id", "")).strip()
        if cid and re.search(r"\s", cid):
            dropped.append(cid)
            continue
        kept.append(c)

    if dropped:
        logger.info(
            "[EXTRACT] Whitespace-ID safety net dropped %s non-clause reference IDs (space in ID → citation to another standard, e.g. Bibliography entry, not a real control): %s",
            len(dropped),
            dropped,
        )
    return kept


# ---------------------------------------------------------------------------
# DETERMINISTIC, TEXT-VERIFIED safety nets #5 and #6.
#
# These cross-check the LLM's output directly against the raw source
# `text`, so they behave identically every run. Both are driven purely by
# what is actually PRINTED in the document at runtime, never by a
# framework name/version, so they only activate for documents that
# genuinely show the corresponding structural signal.
# ---------------------------------------------------------------------------

_STANDALONE_CONTROL_LABEL_RE = re.compile(r"(?<![A-Z])Control(?![A-Z])", re.IGNORECASE)
_STANDALONE_OBJECTIVE_LABEL_RE = re.compile(r"(?<![A-Z])Objective\s*:", re.IGNORECASE)
_ANNEX_A_HEADING_RE = re.compile(r"\bAnnex\s+A\b", re.IGNORECASE)
_LETTER_PREFIXED_ID_RE = re.compile(r"\b[A-Z]\.\d+(?:\.\d+){1,3}\b")

# How far (in characters) to look around an ID's occurrence in the raw text
# when checking for a nearby "Control" label. This is intentionally wide
# because pdfplumber's column-linearization can push a control's own label
# well past a few hundred characters away — but since this check is now
# LOG-ONLY (see note below), the window size only affects the accuracy of
# the diagnostic warning, never whether a control is kept or dropped.
_LABEL_PROXIMITY_WINDOW = 1500


def detect_label_based_document(text: str) -> bool:
    """
    Deterministic detection of whether this document uses the explicit
    "Control" / "Objective:" labelling convention (some Annex-catalog
    editions print this literally, e.g. ISO/IEC 27001:2005 and :2013).

    Requires BOTH markers to occur repeatedly (not just once) so an
    incidental, ordinary use of the English word "control" somewhere in
    prose can never trigger this by itself.
    """
    control_hits = len(_STANDALONE_CONTROL_LABEL_RE.findall(text))
    objective_hits = len(_STANDALONE_OBJECTIVE_LABEL_RE.findall(text))
    is_label_based = control_hits >= 5 and objective_hits >= 3
    logger.info(
        "[EXTRACT] Document style check — literal 'Control' label occurrences=%s, literal 'Objective:' label occurrences=%s -> %s",
        control_hits,
        objective_hits,
        "LABEL-BASED document" if is_label_based else "no explicit label convention detected",
    )
    return is_label_based


def verify_against_control_labels(text: str, controls: list) -> None:
    """
    Diagnostic-only check (does NOT modify the controls list) — only run
    when detect_label_based_document(text) is True.

    Historically this function DROPPED any Control_id for which the
    literal word "Control" wasn't found within a fixed window right after
    the ID's position in the raw source text. That approach caused a real
    production incident: pdfplumber's column-linearization of Annex-style
    tables can put a control's own "Control" label much farther from its
    ID than any fixed window can reliably cover, so genuine controls were
    being deleted purely because of this proximity check.

    This function is now LOG-ONLY: it still reports which IDs it could not
    verify nearby a "Control" label, purely for visibility/debugging, but
    it NEVER removes anything from the list. Real filtering for this
    document type is handled by the deterministic, content-based safety
    nets (drop_objective_only_controls, drop_parent_prefix_duplicates)
    and the structural annex-catalog check below, none of which depend on
    character distance in text that may have been reordered by PDF
    column-linearization.
    """
    if not controls:
        return

    unverified = []
    for c in controls:
        if not isinstance(c, dict):
            continue
        cid = str(c.get("Control_id", "")).strip()
        if not cid:
            continue

        idx = text.find(cid)
        if idx == -1:
            # ID doesn't appear verbatim (OCR noise, etc.) — can't verify,
            # not evidence of anything wrong. Skip silently.
            continue

        start = max(0, idx - _LABEL_PROXIMITY_WINDOW)
        end = idx + _LABEL_PROXIMITY_WINDOW
        window = text[start:end]
        if not _STANDALONE_CONTROL_LABEL_RE.search(window):
            unverified.append(cid)

    if unverified:
        logger.info(
            "[EXTRACT] Label-proximity diagnostic (LOG-ONLY, nothing dropped): %s candidate(s) had no literal 'Control' label within %s chars of their ID in the source text — likely due to column-reordering in PDF text extraction, not a sign these are actually invalid: %s",
            len(unverified),
            _LABEL_PROXIMITY_WINDOW,
            unverified,
        )


def detect_annex_style_document(text: str) -> bool:
    """
    Deterministic detection of an Annex-style, letter-prefixed control
    catalog — the structural pattern shared by ISO/IEC 27001 Annex A across
    ALL of its editions (2005, 2013, 2022), independent of whether that
    particular edition also happens to print literal "Objective:"/"Control"
    labels.

    Two structural signals, both checked directly against the raw text:
      1. The literal heading "Annex A" appears somewhere in the document.
      2. Letter-prefixed multi-part IDs (A.5.1, A.5.1.1, ...) appear
         repeatedly (a density threshold, so one incidental reference
         elsewhere doesn't trigger this).
    """
    has_annex_heading = bool(_ANNEX_A_HEADING_RE.search(text))
    letter_id_count = len(_LETTER_PREFIXED_ID_RE.findall(text))
    is_annex_style = has_annex_heading and letter_id_count >= 8
    logger.info(
        "[EXTRACT] Annex-style catalog check — 'Annex A' heading found=%s, letter-prefixed multi-part ID occurrences=%s -> %s",
        has_annex_heading,
        letter_id_count,
        "ANNEX-STYLE CATALOG document" if is_annex_style else "not an annex-style catalog",
    )
    return is_annex_style


def restrict_to_letter_prefixed_catalog(controls: list) -> list:
    """
    Safety net #6 (deterministic, SAFE to drop with) — only applied when
    detect_annex_style_document(text) is True.

    In a confirmed Annex-style catalog document, only letter-prefixed,
    3+ part IDs (A.5.1, A.5.1.1, ...) are genuine catalog controls. Any
    purely numeric ID (e.g. "4.1", "5.3" — from an un-labelled main clause
    body sitting alongside the Annex) is dropped here.

    This is SAFE to act on (unlike the proximity check above) because it
    depends only on the SHAPE of the ID itself — never on character
    distance in text that may have been reordered by PDF column
    linearization. A genuine ID like "A.5.1.1" is unaffected by column
    scrambling; it is either present in the extracted candidate list or
    it isn't.
    """
    if not controls:
        return controls

    kept, dropped = [], []
    for c in controls:
        if not isinstance(c, dict):
            kept.append(c)
            continue
        cid = str(c.get("Control_id", "")).strip()
        parts = split_id(cid)
        if parts and parts[0] and parts[0][0].isalpha() and len(parts) >= 3:
            kept.append(c)
        else:
            dropped.append(cid)

    if dropped:
        logger.info(
            "[EXTRACT] Annex-catalog safety net dropped %s non-lettered/shallow candidate(s) — this document uses an Annex-style letter-prefixed catalog, so only A.X.Y(.Z)-style controls count here: %s",
            len(dropped),
            dropped,
        )
    return kept


def _control_entry(ctrl: dict, idx: int, resource_type: str) -> tuple[str, dict, str]:
    ctrl_id = str(ctrl.get("Control_id") or f"CTR-{idx + 1:03d}").strip()
    if resource_type == "framework":
        name = str(ctrl.get("Control_name") or "").strip()
        description = str(ctrl.get("Control_description") or "").strip()
        raw_points = ctrl.get("Deployment_points") or ""
    else:
        name = str(ctrl.get("Client_control_name") or ctrl.get("Control_name") or "").strip()
        description = str(
            ctrl.get("Client_control_description") or ctrl.get("Control_description") or ""
        ).strip()
        raw_points = ctrl.get("Client_deployment_points") or ctrl.get("Deployment_points") or ""
    return (
        ctrl_id,
        {
            "id": ctrl_id,
            "name": name.lower() if name else ctrl_id,
            "description": description,
            "deployment_points": parse_deployment_points(raw_points),
            "weightage": ctrl.get("weightage", 10),
            "remark": str(ctrl.get("remark", "")),
        },
        str(ctrl.get("Section_name") or "").strip(),
    )


def _sub_control_entries(ctrl_id: str, ordered_ids: list[str], control_by_id: dict[str, dict]) -> list[dict]:
    entries = []
    for other_id in ordered_ids:
        other_parts = split_id(other_id)
        if len(other_parts) < 4 or ".".join(other_parts[:-1]) != ctrl_id:
            continue
        sub_obj = control_by_id[other_id]
        entries.append(
            {
                "id": sub_obj["id"],
                "name": sub_obj["name"],
                "description": sub_obj["description"],
                "deployment_points": sub_obj["deployment_points"],
                "weightage": sub_obj.get("weightage", 10),
                "remark": sub_obj.get("remark", ""),
            }
        )
        logger.debug("[STRUCTURE] %s -> sub-control of %s", other_id, ctrl_id)
    return entries


def _structure_section_key(ctrl_id: str) -> str:
    parts = split_id(ctrl_id)
    if not parts or not parts[0] or parts[0] == "CTR":
        return "NOSEC"
    if parts[0].isdigit():
        return parts[0]
    return f"{parts[0]}.{parts[1]}".upper() if len(parts) >= 2 else parts[0].upper()


def _ensure_structure_section(sections: dict, section_key: str, display_name: str) -> None:
    if section_key and section_key not in sections:
        sections[section_key] = {
            "id": section_key,
            "name": (clean_section_name(display_name).title() if display_name else f"Section {section_key}"),
            "controls": [],
        }


def _is_sub_control(ctrl_id: str, control_by_id: dict[str, dict]) -> bool:
    parts = split_id(ctrl_id)
    parent_id = ".".join(parts[:-1]) if len(parts) >= 4 else ""
    return parent_id in control_by_id


def _build_structure_root(
    ctrl_id: str,
    ctrl_obj: dict,
    ordered_ids: list[str],
    control_by_id: dict[str, dict],
) -> dict:
    entry = {
        "id": ctrl_obj["id"],
        "name": ctrl_obj["name"],
        "description": ctrl_obj["description"],
        "deployment_points": ctrl_obj["deployment_points"],
        "weightage": ctrl_obj.get("weightage", 10),
        "remark": ctrl_obj.get("remark", ""),
    }
    sub_controls = _sub_control_entries(ctrl_id, ordered_ids, control_by_id)
    if sub_controls:
        entry["controls"] = sub_controls
    return entry


def _index_structure_controls(
    controls: list,
    resource_type: str,
) -> tuple[dict[str, dict], dict[str, dict[str, str]]]:
    control_by_id: dict[str, dict] = {}
    section_for_control: dict[str, dict[str, str]] = {}
    for index, control in enumerate(controls):
        control_id, control_object, section_name = _control_entry(control, index, resource_type)
        control_by_id[control_id] = control_object
        section_for_control[control_id] = {"name": section_name}
    return control_by_id, section_for_control


def _add_structure_roots(
    ordered_ids: list[str],
    control_by_id: dict[str, dict],
    section_for_control: dict[str, dict[str, str]],
    sections: dict[str, dict],
) -> tuple[int, int]:
    added_as_root = 0
    added_as_sub = 0
    for control_id in ordered_ids:
        control_object = control_by_id[control_id]
        if _is_sub_control(control_id, control_by_id):
            added_as_sub += 1
            parent_id = ".".join(split_id(control_id)[:-1])
            logger.debug("[STRUCTURE] %s -> sub-control of %s", control_id, parent_id)
            continue

        section_key = _structure_section_key(control_id)
        section_name = section_for_control.get(control_id, {}).get("name") or section_key
        _ensure_structure_section(sections, section_key, section_name)
        if not section_key:
            continue

        control_entry = _build_structure_root(control_id, control_object, ordered_ids, control_by_id)
        sections[section_key]["controls"].append(control_entry)
        added_as_root += 1
        logger.debug("[STRUCTURE] %s -> root control in section %s", control_id, section_key)
    return added_as_root, added_as_sub


def convert_to_section_structure(controls: list, resource_type: str = "framework") -> list:
    """
    Convert flat control list to section-wise nested structure with hierarchical support.

    Hierarchy auto-detection from control ID:
    - A.5 = Section + Control (2 parts)
    - A.5.1 = Control (3 parts, belongs to section A)
    - A.5.1.1 = Sub-control of A.5.1 (4+ parts)

    NO HARDCODING - purely dynamic based on ID structure.
    """
    if not controls:
        logger.warning("[STRUCTURE] Empty controls list")
        return []

    sections: dict[str, dict] = {}
    control_by_id, section_for_control = _index_structure_controls(controls, resource_type)

    logger.debug("[STRUCTURE] Collected %s controls", len(control_by_id))

    # Iterate in natural (hierarchical) ID order so logs and the resulting
    # section['controls'] lists read sequentially — cosmetic only, does
    # not change which section/parent a control ends up under.
    ordered_ids = sorted(control_by_id.keys(), key=natural_sort_key)

    added_as_root, added_as_sub = _add_structure_roots(
        ordered_ids,
        control_by_id,
        section_for_control,
        sections,
    )

    result = list(sections.values())
    root_cnt = sum(len(s["controls"]) for s in result)
    sub_cnt = sum(sum(len(c.get("controls", [])) for c in s["controls"]) for s in result)
    logger.debug(
        "[STRUCTURE]  %s sections | %s root | %s sub-controls | (added: %s root, %s sub)",
        len(result),
        root_cnt,
        sub_cnt,
        added_as_root,
        added_as_sub,
    )
    return result


def _format_deployment_point(item: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": item["id"],
        "name": item["name"],
        "status": item.get("status", "pending"),
        "path": item.get("path", ""),
        "source": item.get("source", ""),
        "weightage": item.get("weightage", 10),
        "remark": item.get("remark", ""),
    }


def parse_deployment_point_item(item: Any, index: int) -> dict | None:
    if isinstance(item, dict):
        item_id = str(item.get("id") or f"DP-{index + 1:03d}").strip()
        name = str(item.get("name") or item.get("dp") or "").strip()
        if not name:
            return None
        return _format_deployment_point(
            {
                "id": item_id,
                "name": name,
                "status": item.get("status", "pending"),
                "path": item.get("path", ""),
                "source": item.get("source", ""),
                "weightage": item.get("weightage", 10),
                "remark": str(item.get("remark", "")),
            }
        )

    line = re.sub(r"^\d+[\.\)]\s*", "", str(item).strip()).strip()
    if not line:
        return None
    parsed = parse_deployment_point(line)
    item_id, name = parsed if parsed else (f"DP-{index + 1:03d}", line)
    return _format_deployment_point({"id": item_id, "name": name}) if name else None


def _reindex_deployment_points(items: list[dict]) -> list[dict]:
    for index, item in enumerate(items, start=1):
        item["id"] = f"DP-{index:03d}"
    return items


def parse_deployment_points(raw: Any) -> list:
    """
    Parse deployment points string or list into structured list of dicts.
    Purely parses whatever genuine deployment points are present in `raw`
    — does NOT fabricate or pad with any hardcoded/generic text. Count
    guarantees (if any) are the responsibility of the upstream extraction
    stage (_validate_deployment_points), not this parser.
    Deduplication is NOT run here; it is reserved exclusively for merge time.
    """
    raw = raw or ""
    source_items = (
        raw if isinstance(raw, list) else [line for line in str(raw).strip().splitlines() if line.strip()]
    )
    result = [
        parsed
        for index, item in enumerate(source_items)
        if (parsed := parse_deployment_point_item(item, index)) is not None
    ]
    return _reindex_deployment_points(result)
