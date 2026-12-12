"""
Control Merger Service — Cumulative merge of independent document extractions
Merges extracted controls when multiple files are uploaded to same framework
"""

import difflib
import logging
import re
from typing import Any

logger = logging.getLogger(__name__)


def _remove_parenthetical_text(name: str) -> str:
    result = []
    index = 0
    while index < len(name):
        if name[index] != "(":
            result.append(name[index])
            index += 1
            continue

        while result and result[-1] in " \t":
            result.pop()
        index += 1
        while index < len(name) and name[index] != ")":
            index += 1
        if index < len(name):
            index += 1
    return "".join(result)


def clean_section_name(name: str) -> str:
    if not name:
        return ""
    original = name
    # Remove anything in parenthesis (including the parenthesis)
    name = _remove_parenthetical_text(name)
    # Remove leading numbers and prefixes (e.g., "3. ", "10 - ", "A.5 ")
    name = re.sub(r"^(?:\d+|[A-Za-z]\.\d+(?:\.\d+)*)[\.\-\s]+", "", name)
    # Remove trailing section numbers at the end (e.g., "Context Of The Organization 4")
    name = _remove_trailing_section_number(name)
    cleaned = name.strip()
    return cleaned if cleaned else original.strip()


def _remove_trailing_section_number(name: str) -> str:
    end = len(name)
    while end and name[end - 1].isspace():
        end -= 1

    digit_start = end
    while digit_start and name[digit_start - 1].isdecimal():
        digit_start -= 1
    digit_count = end - digit_start
    if not 1 <= digit_count <= 2:
        return name

    separator_start = digit_start
    while separator_start and (name[separator_start - 1].isspace() or name[separator_start - 1] in ".-:"):
        separator_start -= 1
    return name[:separator_start] if separator_start < digit_start else name


def _section_key(section: dict[str, Any]) -> str:
    section_id = (section.get("id") or "").lower().strip()
    section_name = (section.get("name") or "").lower().strip()
    return section_id or section_name


def _copy_section(section: dict[str, Any]) -> dict[str, Any]:
    copied_controls = []
    for control in section.get("controls", []):
        c_copy = dict(control)
        if "deployment_points" in c_copy and isinstance(c_copy["deployment_points"], list):
            c_copy["deployment_points"] = [
                dict(dp) for dp in c_copy["deployment_points"] if isinstance(dp, dict)
            ]
        copied_controls.append(c_copy)
    return {
        "id": section.get("id"),
        "name": clean_section_name(str(section.get("name") or "")),
        "controls": copied_controls,
    }


def _index_controls(
    controls: list[dict[str, Any]],
) -> tuple[dict[str, dict[str, Any]], dict[str, dict[str, Any]]]:
    by_id = {control.get("id", "").strip(): control for control in controls if control.get("id")}
    by_name = {
        control.get("name", "").lower().strip(): control for control in controls if control.get("name")
    }
    return by_id, by_name


def _normalize_text_for_similarity(text: str) -> str:
    if not text:
        return ""
    text = text.lower()
    text = re.sub(r"[^\w\s]", "", text)
    return re.sub(r"\s+", " ", text).strip()


def _clean_tokens(text: str) -> list[str]:
    """Extract clean token list dynamically without any hardcoded word lists or stop-words sets."""
    if not text:
        return []
    cleaned = re.sub(r"[^\w\s]", " ", text.lower())
    return [t for t in cleaned.split() if len(t) > 1]


def _are_dps_semantically_equivalent(dp1_name: str, dp2_name: str) -> bool:
    """
    Multi-layer semantic similarity — any single layer matching is enough
    to call it a duplicate. Zero hardcoded words/synonyms; purely
    algorithmic (char-sequence, token-sequence, word-overlap, Jaccard).
    """
    if not dp1_name or not dp2_name:
        return False
    norm1 = _normalize_text_for_similarity(dp1_name)
    norm2 = _normalize_text_for_similarity(dp2_name)
    if not norm1 or not norm2:
        return False
    if norm1 == norm2:
        return True

    # Layer 1: full character sequence ratio
    seq_ratio = difflib.SequenceMatcher(None, norm1, norm2).ratio()
    if seq_ratio >= 0.45:
        return True

    tokens1 = _clean_tokens(dp1_name)
    tokens2 = _clean_tokens(dp2_name)
    set1 = set(tokens1)
    set2 = set(tokens2)
    intersection = set1.intersection(set2)
    if not tokens1 or not tokens2 or not intersection:
        return False

    # Layer 2: word-order sequence similarity
    token_seq_ratio = difflib.SequenceMatcher(None, tokens1, tokens2).ratio()
    # Layer 3 & 4: overlap relative to smaller sentence / Jaccard — independent, not ANDed
    min_len = min(len(set1), len(set2))
    overlap_ratio = len(intersection) / min_len if min_len > 0 else 0
    jaccard_ratio = len(intersection) / len(set1.union(set2)) if set1.union(set2) else 0

    return token_seq_ratio >= 0.25 or overlap_ratio >= 0.50 or jaccard_ratio >= 0.30


def deduplicate_control_deployment_points(points: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Deduplicate deployment points in a control based on semantic equivalence."""
    unique_points: list[dict[str, Any]] = []
    for point in points:
        if not isinstance(point, dict):
            continue
        p_name = (point.get("name") or "").strip()
        if not p_name:
            continue
        is_dup = any(
            _are_dps_semantically_equivalent(p_name, existing.get("name", "")) for existing in unique_points
        )
        if not is_dup:
            unique_points.append(dict(point))

    for idx, pt in enumerate(unique_points, start=1):
        pt["id"] = f"DP-{idx:03d}"
    return unique_points


def _merge_deployment_points(
    existing: dict[str, Any], incoming: dict[str, Any], summary: dict[str, int], control_id: str = ""
) -> None:
    # Preserve existing DPs intact — never delete or shrink existing DPs
    points = [dict(dp) for dp in existing.get("deployment_points", []) if isinstance(dp, dict)]
    initial_count = len(points)
    incoming_dps = incoming.get("deployment_points", [])
    skipped_count = 0
    added_count = 0

    for new_point in incoming_dps:
        point_name = (new_point.get("name") or "").strip()
        if not point_name:
            continue

        # Check semantic equivalence against all existing DPs
        is_duplicate = any(
            _are_dps_semantically_equivalent(point_name, existing_dp.get("name", ""))
            for existing_dp in points
            if isinstance(existing_dp, dict)
        )
        if is_duplicate:
            skipped_count += 1
            continue

        points.append(
            {
                "id": f"DP-{len(points) + 1:03d}",
                "name": point_name,
                "status": "pending",
                "path": "",
                "source": "",
                "weightage": 0,
                "remark": "",
            }
        )
        added_count += 1
        summary["new_dps"] += 1

    existing["deployment_points"] = points

    if incoming_dps:
        c_label = f"[{control_id}]" if control_id else "[MERGE-DP]"
        logger.info(
            "%s DPs: Existing=%s | Incoming=%s | Skipped Duplicate=%s | Added New=%s | Final Total=%s",
            c_label,
            initial_count,
            len(incoming_dps),
            skipped_count,
            added_count,
            len(points),
        )


def _merge_existing_control(
    existing: dict[str, Any],
    incoming: dict[str, Any],
    control_id: str,
    control_name: str,
    summary: dict[str, int],
) -> None:
    if incoming.get("description"):
        existing["description"] = incoming["description"]
    _merge_deployment_points(existing, incoming, summary, control_id=control_id)
    summary["merged_controls"] += 1
    logger.debug("[MERGE] Merged control: %s (%s)", control_id, control_name)


def _merge_section_controls(
    old_controls: list[dict[str, Any]],
    new_controls: list[dict[str, Any]],
    summary: dict[str, int],
) -> None:
    controls_by_id, controls_by_name = _index_controls(old_controls)
    for new_control in new_controls:
        control_id = (new_control.get("id") or "").strip()
        control_name = (new_control.get("name") or "").lower().strip()
        existing = controls_by_id.get(control_id) or controls_by_name.get(control_name)
        if existing:
            _merge_existing_control(existing, new_control, control_id, control_name, summary)
            continue

        old_controls.append(new_control)
        if control_id:
            controls_by_id[control_id] = new_control
        if control_name:
            controls_by_name[control_name] = new_control
        summary["new_controls"] += 1
        summary["new_dps"] += (
            len(new_control.get("deployment_points", [])) if isinstance(new_control, dict) else 0
        )
        logger.debug("[MERGE] Added new control: %s (%s)", control_id, control_name)


def _add_new_section(
    section_map: dict[str, dict[str, Any]],
    section_order: list[str],
    section: dict[str, Any],
    summary: dict[str, int],
) -> None:
    key = _section_key(section)
    section_map[key] = {
        "id": section.get("id"),
        "name": clean_section_name(section.get("name")),  # type: ignore
        "controls": list(section.get("controls", [])),
    }
    section_order.append(key)
    controls = section.get("controls", [])
    summary["new_sections"] += 1
    summary["new_controls"] += len(controls)
    summary["new_dps"] += sum(len(c.get("deployment_points", [])) for c in controls if isinstance(c, dict))
    logger.debug("[MERGE] Added new section: %s with %s controls", section.get("name"), len(controls))


def merge_controls_cumulative(
    old_sections: list[dict[str, Any]], new_sections: list[dict[str, Any]]
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """
    Cumulative merge: old + new → merged sections list.

    Control match: ID (exact) then Name (case-insensitive)
    Rules:
      - Same control exists → description override (new wins), DPs deduplicate by name
      - New control only → add
      - Old control only → keep as-is
      - New section only → append
      - Old section only → keep as-is

    Args:
        old_sections: Previously extracted sections
        new_sections: Newly extracted sections

    Returns:
        (merged_sections, summary) where summary contains merge statistics
    """
    if not old_sections:
        logger.debug("[MERGE] No previous sections, merging new sections from scratch")
        old_sections = []

    if not new_sections:
        logger.debug("[MERGE] No new sections, keeping previous %s sections", len(old_sections))
        return old_sections, {"skipped": "no_new_controls"}

    summary = {"merged_controls": 0, "new_controls": 0, "new_dps": 0, "new_sections": 0}

    sec_map = {_section_key(section): _copy_section(section) for section in old_sections}
    sec_order = [_section_key(section) for section in old_sections]

    # Merge new sections
    for new_sec in new_sections:
        sec_key = _section_key(new_sec)

        if sec_key not in sec_map:
            _add_new_section(sec_map, sec_order, new_sec, summary)
            continue

        _merge_section_controls(sec_map[sec_key]["controls"], new_sec.get("controls", []), summary)

    merged_result = [sec_map[k] for k in sec_order]

    # Re-number sections sequentially for safety (SEC-01, SEC-02, etc.)
    # Wait, if we are grouping by A.5, A.7 etc, we shouldn't overwrite their IDs with SEC-01!
    # Let's keep original ID if it's already structured, or assign SEC- if missing.
    for idx, sec in enumerate(merged_result, 1):
        if isinstance(sec, dict) and not sec.get("id"):
            sec["id"] = f"SEC-{idx:02d}"

    logger.debug(
        "[MERGE] Merge complete | merged=%s | new_controls=%s | new_dps=%s | new_sections=%s | total_sections=%s",
        summary["merged_controls"],
        summary["new_controls"],
        summary["new_dps"],
        summary["new_sections"],
        len(merged_result),
    )

    return merged_result, summary
