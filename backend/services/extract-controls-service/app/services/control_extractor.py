"""
Control Extraction Service — AI-powered extraction using OpenAI GPT-4o-mini
Extracts controls from framework documents with deployment points
"""

import json
import logging
import os
import re
from datetime import UTC, datetime
from functools import lru_cache
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from openai import OpenAI, OpenAIError
from vora_shared import messages as msg

from app.services.clause_scanner import (
    drop_ids_not_in_document_body,
    fill_missing_clause_controls,
    natural_sort_key,
)
from app.services.control_postprocessor import (
    detect_annex_style_document,
    detect_label_based_document,
    drop_ids_with_whitespace,
    drop_parent_prefix_duplicates,
    fix_flattened_category_ids,
    flag_singleton_fabricated_children,
    restrict_to_letter_prefixed_catalog,
    verify_against_control_labels,
)
from app.services.extraction_prompts import (
    build_completeness_prompt,
    build_stage1_prompt,
    build_stage2_prompt,
)

logger = logging.getLogger(__name__)

# Load environment variables from shared .env.
shared_env_path = Path(__file__).resolve().parents[4] / "shared" / ".env"
if shared_env_path.exists():
    load_dotenv(shared_env_path)
else:
    logger.warning("[ENV] Shared .env not found at %s", shared_env_path)


# OpenAI configuration - lazy load to avoid errors during import
@lru_cache(maxsize=1)
def get_openai_client():
    """Get or create OpenAI client"""
    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        logger.error("[OPENAI] OPENAI_API_KEY not found in environment")
        logger.error("[OPENAI] Checked path: %s", shared_env_path)
        raise ValueError(msg.DOCUMENT_EXTRACTION_MESSAGES["OPENAI_API_KEY_NOT_SET"])
    logger.debug("[OPENAI] Client initialized")
    return OpenAI(api_key=api_key)


# Batching configuration for large extractions
DEPLOYMENT_BATCH_SIZE = 10
DEPLOYMENT_MAX_TOKENS = 16000
CONTROL_EXTRACTION_MAX_TOKENS = 16000

# How many extra "did I miss anything?" verification rounds to run after the
# initial extraction. This catches the well-known LLM failure mode where,
# while generating a very long list of similar structured items in one
# shot, the model silently skips a couple of items in the middle of a run
# of closely-numbered siblings (not a truncation — finish_reason=stop, well
# under the token limit — just an omission). Each round only asks about
# whatever is still missing, so cost stays small and it naturally stops
# early once the model confirms nothing more is missing.
COMPLETENESS_MAX_ROUNDS = 2

# How many times to retry a single LLM call if it comes back truncated
# (finish_reason == "content_filter" or "length") before giving up and
# falling back to whatever was salvaged. content_filter truncation is
# NOT a token-limit issue — it can happen even on short, benign responses
# — so a retry is worth attempting even after a successful salvage,
# because the retry may return the FULL response cleanly instead of a
# partial one.
TRUNCATION_RETRY_ATTEMPTS = 3

# How many of the original text chunks (from document loading) go into a
# single Stage-1 extraction call. This is the fix for a real, observed
# failure mode: when ALL chunks of a long document are joined into one
# giant text and extracted in a SINGLE LLM call, the model has to
# enumerate a very long list of similar structured items (100+ controls)
# in one shot — and it silently drops a contiguous run of items somewhere
# in the middle of that long list (a documented LLM behavior, not a
# token-limit/truncation issue: finish_reason=stop, well under max_tokens).
# On a real ISO 27001:2005 extraction this dropped a cluster of controls
# each run, in a DIFFERENT part of the document each time, even though
# Stage 1 was otherwise perfect.
#
# The fix: split the chunks into smaller batches and run Stage-1
# independently on each batch, then merge the results. Each batch only
# has to enumerate a much shorter list, so the "long-list omission"
# failure mode has far less opportunity to occur. This is purely a
# document-chunking strategy — no framework/version/ID is referenced, so
# it applies identically to any document (ISO 27001:2005, :2013, :2022,
# ISO 9001, or anything else).
EXTRACTION_CHUNK_BATCH_SIZE = 15

# How many chunks from the END of one batch are repeated at the START of
# the next batch. This overlap guards against a control's ID and its
# requirement text being split across a batch boundary (e.g. the ID ends
# up as the last line of batch N while its description starts the first
# line of batch N+1) — without overlap, that control could be missed by
# both batches. Duplicate extractions caused by the overlap are removed
# automatically by _merge_by_control_id (dedup by Control_id).
EXTRACTION_CHUNK_OVERLAP = 2


def _log_llm_call(tag: str, response: Any, elapsed: float):
    """Log LLM call results with timing and token usage"""
    try:
        finish_reason = response.choices[0].finish_reason
        usage = getattr(response, "usage", None)
        usage_str = (
            f" | tokens(prompt={usage.prompt_tokens},completion={usage.completion_tokens})" if usage else ""
        )
        logger.debug(
            "[%s] LLM call done in %.1fs | finish_reason=%s%s", tag, elapsed, finish_reason, usage_str
        )
        if finish_reason == "length":
            logger.warning("[%s] Response truncated — hit max_tokens limit", tag)
        elif finish_reason == "content_filter":
            logger.warning(
                "[%s] Response truncated by OpenAI's content filter mid-generation — will attempt to salvage any complete JSON objects already generated",
                tag,
            )
        return finish_reason
    except (AttributeError, TypeError, KeyError, IndexError):
        logger.debug("[%s] LLM call done in %.1fs", tag, elapsed)
        return None


def _advance_string_state(char: str, escape: bool) -> tuple[bool, bool]:
    if escape:
        return True, False
    if char == "\\":
        return True, True
    if char == '"':
        return False, False
    return True, False


def _last_complete_json_object_end(text: str, start: int) -> int:
    depth = 0
    last_complete_end = -1
    in_string = False
    escape = False
    for index in range(start, len(text)):
        char = text[index]
        if in_string:
            in_string, escape = _advance_string_state(char, escape)
            continue
        if char == '"':
            in_string = True
        elif char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                last_complete_end = index
    return last_complete_end


def _salvage_json_array(raw_text: str) -> list:
    """
    Best-effort recovery for a JSON array that got cut off mid-generation
    (e.g. finish_reason == "content_filter" or "length" truncating the
    response before the closing "]"). Rather than discarding every control
    the model already produced, walk backwards to the last COMPLETE "}"
    object boundary, close the array there, and parse just that valid
    prefix. Returns [] if nothing salvageable is found.

    This never invents data — it only recovers objects that were already
    fully generated by the model before the cutoff.
    """
    if not raw_text:
        return []

    text = raw_text.strip()

    start = text.find("[")
    if start == -1:
        return []

    last_complete_end = _last_complete_json_object_end(text, start)
    if last_complete_end == -1:
        return []

    salvaged = text[start : last_complete_end + 1] + "]"
    try:
        result = json.loads(salvaged)
        if isinstance(result, list):
            return result
    except json.JSONDecodeError:
        pass
    return []


def _merge_by_control_id(*lists: list) -> list:
    """
    Merge several candidate-control lists into one, deduplicated by
    Control_id (first occurrence wins). Used to combine salvaged results
    across multiple retry attempts — and now also across multiple
    Stage-1 batches — so a partial win from one batch/attempt and a
    different partial win from another aren't wasted; the union is kept.
    """
    seen = set()
    merged = []
    for lst in lists:
        for item in lst:
            if not isinstance(item, dict):
                continue
            cid = str(item.get("Control_id", "")).strip()
            key = cid or id(item)
            if key in seen:
                continue
            seen.add(key)
            merged.append(item)
    return merged


# ---------------------------------------------------------------------------
# Structural safety nets (version-agnostic — no framework/version/ID is ever
# hardcoded below; everything is derived from the SHAPE/CONTENT of the
# IDs/text, never from a fixed "depth" number, because real standards mix
# depths freely — e.g. in ISO 9001, "4.1" IS a leaf control (own requirement
# text) while "4.2" is NOT (pure heading; its real requirements live one
# level deeper, under 4.2.1..4.2.4). Depth alone can never tell these apart
# — only CONTENT (does this ID have its own requirement text, or only
# child headings?) can.
# ---------------------------------------------------------------------------


def _run_completeness_attempt(prompt: str, round_num: int, attempt: int) -> tuple[list | None, bool]:
    try:
        t_start = datetime.now(UTC)
        response = get_openai_client().chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role": "user", "content": prompt}],
            temperature=0,
            max_tokens=CONTROL_EXTRACTION_MAX_TOKENS,
            timeout=3600,
        )
        elapsed = (datetime.now(UTC) - t_start).total_seconds()
        finish_reason = _log_llm_call(
            f"EXTRACT-COMPLETENESS-round{round_num}{'' if attempt == 1 else f'-retry{attempt}'}",
            response,
            elapsed,
        )
        raw_content = response.choices[0].message.content
        return _parse_completeness_response(raw_content, round_num, attempt, finish_reason)
    except (OpenAIError, OSError, RuntimeError, ValueError, TypeError, KeyError):
        logger.exception("[EXTRACT] Completeness round %s attempt %s API error", round_num, attempt)
        return None, attempt < TRUNCATION_RETRY_ATTEMPTS


def _parse_completeness_response(
    raw_content: str, round_num: int, attempt: int, finish_reason: str | None
) -> tuple[list | None, bool]:
    try:
        return json.loads(raw_content), False
    except json.JSONDecodeError:
        salvaged = _salvage_json_array(raw_content)
        if salvaged:
            if attempt < TRUNCATION_RETRY_ATTEMPTS:
                logger.info(
                    "[EXTRACT] Completeness round %s attempt %s: salvaged %s item(s) from truncated response (finish_reason=%s) — retrying for a fuller result...",
                    round_num,
                    attempt,
                    len(salvaged),
                    finish_reason,
                )
                return None, True
            return salvaged, False
        if attempt < TRUNCATION_RETRY_ATTEMPTS:
            logger.warning(
                "[EXTRACT] Completeness round %s attempt %s: unparsable and nothing salvageable (finish_reason=%s) — retrying...",
                round_num,
                attempt,
                finish_reason,
            )
            return None, True
        logger.info(
            "[EXTRACT] Completeness round %s: all %s attempts unparsable — stopping completeness check",
            round_num,
            TRUNCATION_RETRY_ATTEMPTS,
        )
        return None, False


def _run_completeness_round(prompt: str, round_num: int) -> list | None:
    for attempt in range(1, TRUNCATION_RETRY_ATTEMPTS + 1):
        result, retry = _run_completeness_attempt(prompt, round_num, attempt)
        if not retry:
            return result
    return None


def _new_completeness_items(round_missing: list, seen_ids: set[str]) -> list:
    new_items = []
    for item in round_missing:
        if not isinstance(item, dict):
            continue
        cid = str(item.get("Control_id", "")).strip()
        if cid and cid not in seen_ids:
            new_items.append(item)
            seen_ids.add(cid)
    return new_items


def _run_completeness_check(text: str, controls: list, structural_rule: str) -> list:
    """
    Dynamic, framework-agnostic gap-fill pass (no ID/section/framework name
    is ever hardcoded here). Re-scans the same text against the
    already-found IDs to catch any controls the extraction still skipped
    (a known long-list omission pattern, not a truncation/token-limit
    issue). Acts as a second-layer safety net on top of the batched
    Stage-1 extraction — most gaps should already be closed by batching,
    but this still catches anything a batch boundary might have missed.
    """
    if not controls:
        return controls

    all_controls = list(controls)
    seen_ids = {
        str(c.get("Control_id", "")).strip()
        for c in all_controls
        if isinstance(c, dict) and c.get("Control_id")
    }

    if not seen_ids:
        return all_controls

    for round_num in range(1, COMPLETENESS_MAX_ROUNDS + 1):
        schema_fields = '{"Control_id": "","Control_name": "","Control_type":"","Control_description": "","Section_name": ""}'
        completeness_prompt = build_completeness_prompt(text, seen_ids, structural_rule, schema_fields)
        round_missing = _run_completeness_round(completeness_prompt, round_num)
        if round_missing is None:
            break
        if not isinstance(round_missing, list) or not round_missing:
            logger.debug(
                "[EXTRACT] Completeness round %s: model found nothing missing — extraction confirmed complete",
                round_num,
            )
            break

        new_items = _new_completeness_items(round_missing, seen_ids)
        if not new_items:
            logger.info(
                "[EXTRACT] Completeness round %s: model returned items but all were already-known duplicates — stopping check",
                round_num,
            )
            break

        logger.info(
            "[EXTRACT] Completeness round %s: found %s previously-missed control(s): %s",
            round_num,
            len(new_items),
            [str(i.get("Control_id", "")) for i in new_items],
        )
        all_controls.extend(new_items)

    return all_controls


def _make_chunk_batches(chunks: Any, batch_size: int, overlap: int) -> list:
    """
    Split the document's text chunks into overlapping batches for Stage-1
    extraction, instead of joining everything into one giant string for a
    single LLM call. Purely mechanical (index-based) — no content
    inspection, no framework/version awareness, so it applies identically
    to any document regardless of size or structure.

    If `chunks` isn't a list (e.g. already a single string) or is small
    enough to fit in one batch, returns a single batch — behavior is
    unchanged for short documents (e.g. a short ISO 9001 excerpt with
    fewer than `batch_size` chunks still goes through exactly one call,
    exactly like before).
    """
    if not isinstance(chunks, list):
        return [str(chunks)]

    n = len(chunks)
    if n <= batch_size:
        return [" ".join(chunks)]

    step = max(1, batch_size - overlap)
    batches = []
    i = 0
    while i < n:
        batch_chunks = chunks[i : i + batch_size]
        batches.append(" ".join(batch_chunks))
        if i + batch_size >= n:
            break
        i += step
    return batches


def _parse_stage1_response(
    raw_content: str, tag: str, attempt: int, finish_reason: str | None, best_salvage: list
) -> tuple[list, list, bool]:
    try:
        parsed = json.loads(raw_content)
        if isinstance(parsed, list):
            return parsed, best_salvage, False
        logger.warning(
            "[EXTRACT] %s attempt %s: parsed JSON was not a list — treating as empty", tag, attempt
        )
        return [], best_salvage, False
    except json.JSONDecodeError as exc:
        logger.warning(
            "[EXTRACT] %s attempt %s: JSON decode failed (finish_reason=%s): %s. Attempting salvage...",
            tag,
            attempt,
            finish_reason,
            exc,
        )
        salvaged = _salvage_json_array(raw_content)
        if salvaged:
            best_salvage = _merge_by_control_id(best_salvage, salvaged)
        return [], best_salvage, attempt < TRUNCATION_RETRY_ATTEMPTS


def _run_stage1_attempt(prompt: str, tag: str, attempt: int, best_salvage: list) -> tuple[list, list, bool]:
    try:
        t_start = datetime.now(UTC)
        response = get_openai_client().chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role": "user", "content": prompt}],
            temperature=0,
            max_tokens=CONTROL_EXTRACTION_MAX_TOKENS,
            timeout=3600,
        )
        elapsed = (datetime.now(UTC) - t_start).total_seconds()
        finish_reason = _log_llm_call(f"{tag}{'' if attempt == 1 else f'-retry{attempt}'}", response, elapsed)
        return _parse_stage1_response(
            response.choices[0].message.content, tag, attempt, finish_reason, best_salvage
        )
    except (OpenAIError, OSError, RuntimeError, ValueError, TypeError, KeyError):
        logger.exception("[EXTRACT] %s attempt %s API error", tag, attempt)
        return [], best_salvage, attempt < TRUNCATION_RETRY_ATTEMPTS


def _run_stage1_call(prompt: str, tag: str) -> list:
    """
    Run one Stage-1 LLM call for a single batch, with the same
    truncation-retry/salvage behavior the old single-call code had.
    Returns a list of candidate control dicts (possibly empty on total
    failure — callers should treat an empty list from one batch as "no
    controls found in this slice", not as a fatal error for the whole
    extraction, since other batches may still succeed).
    """
    best_salvage: list = []

    for attempt in range(1, TRUNCATION_RETRY_ATTEMPTS + 1):
        result, best_salvage, retry = _run_stage1_attempt(prompt, tag, attempt, best_salvage)
        if result or not retry:
            return result or best_salvage

    return best_salvage


# ---------------------------------------------------------------------------
# Deployment-points guarantee helpers (THE FIX)
#
# Two related bugs this addresses:
#   1) Deployment point COUNT was inconsistent (sometimes 4, sometimes 5)
#      because the old Stage-2 prompt literally asked for "4-5 points".
#   2) Deployment points were sometimes 0/empty entirely, because any
#      control whose description was <=100 chars was SKIPPED from Stage 2
#      completely and hard-set to "" (see the old needs_dp/no_dp_needed
#      split). A control with an empty/short/low-quality description
#      would silently end up with zero deployment points in the UI.
#
# Fix: every control now goes through Stage 2, the prompt strictly
# requires exactly 5 points, and — regardless of what the LLM actually
# returns — _validate_deployment_points() deterministically pads/trims
# the result to guarantee exactly 5 points every single time. This never
# depends on the LLM "behaving"; it's enforced in code after the fact.
# ---------------------------------------------------------------------------


def _generate_default_deployment_points(control_name: str) -> str:
    """
    Generate 5 generic-but-sensible deployment points when the control's
    description is too thin/empty for the LLM to derive real steps from.
    Used as a guaranteed fallback so a control NEVER ends up with 0 points.
    """
    name = (control_name or "this control").strip() or "this control"
    points = [
        f"Assign clear ownership and responsibility for implementing {name}.",
        f"Document the policy or procedure required to operationalize {name}.",
        f"Communicate the requirements of {name} to all relevant personnel.",
        f"Establish periodic monitoring/review to verify {name} is being followed.",
        f"Maintain records or evidence demonstrating {name} is implemented and maintained.",
    ]
    return "\n".join(f"{i + 1}. {p}" for i, p in enumerate(points))


def _validate_deployment_points(raw: Any, control_name: str = "") -> str:
    """
    Deterministic safety net: guarantees the returned string ALWAYS has
    EXACTLY 5 numbered deployment points, no matter what the LLM returned
    (0, 3, 4, 6, malformed, or empty). This is what actually fixes the
    "sometimes 4, sometimes 0" bug — it doesn't rely on the LLM behaving,
    it enforces the count in code after the fact.
    """
    if not raw or not str(raw).strip():
        return _generate_default_deployment_points(control_name)

    raw_str = str(raw).strip()
    points = re.split(r"(?m)(?:^|\r?\n)[ \t]*\d+\.[ \t]+", raw_str)
    points = [p.strip() for p in points if p.strip()]

    if not points:
        return _generate_default_deployment_points(control_name)

    if len(points) > 5:
        points = points[:5]
    elif len(points) < 5:
        default_texts = [
            re.sub(r"^\d+\.\s*", "", d) for d in _generate_default_deployment_points(control_name).split("\n")
        ]
        i = 0
        while len(points) < 5 and i < len(default_texts):
            if default_texts[i] not in points:
                points.append(default_texts[i])
            i += 1
        while len(points) < 5:
            points.append("Review and reinforce adherence to this control periodically.")

    return "\n".join(f"{i + 1}. {p}" for i, p in enumerate(points))


def _apply_deployment_points(batch: list, response_controls: list | None = None) -> list:
    response_map = {
        str(control.get("Control_id", "")).strip(): control.get("Deployment_points", "")
        for control in (response_controls or [])
        if isinstance(control, dict) and str(control.get("Control_id", "")).strip()
    }
    for control in batch:
        control_id = str(control.get("Control_id", "")).strip()
        control_name = str(control.get("Control_name", "")).strip()
        raw_points = response_map.get(control_id, control.get("Deployment_points", ""))
        control["Deployment_points"] = _validate_deployment_points(raw_points, control_name)
    return batch


def _run_stage2_batch(batch: list, batch_num: int) -> list:
    t_start = datetime.now(UTC)
    finish_reason = None
    try:
        response = get_openai_client().chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role": "user", "content": build_stage2_prompt(batch)}],
            temperature=0,
            max_tokens=DEPLOYMENT_MAX_TOKENS,
            timeout=3600,
        )
        elapsed = (datetime.now(UTC) - t_start).total_seconds()
        finish_reason = _log_llm_call(f"EXTRACT-STAGE2-batch{batch_num}", response, elapsed)
        raw_content = (response.choices[0].message.content or "").strip()
        if raw_content.startswith("```"):
            raw_content = re.sub(r"^```(?:json)?\n?", "", raw_content)
            raw_content = re.sub(r"\n?```$", "", raw_content)
            raw_content = raw_content.strip()

        try:
            batch_result = json.loads(raw_content)
        except json.JSONDecodeError:
            logger.warning("[EXTRACT] DP Batch %s direct json.loads failed, salvaging array...", batch_num)
            batch_result = _salvage_json_array(raw_content)

        merged_batch = _apply_deployment_points(batch, batch_result)
        logger.info(
            "[EXTRACT] DP Batch %s OK — added %s controls, all guaranteed exactly 5 deployment points",
            batch_num,
            len(merged_batch),
        )
        return merged_batch
    except json.JSONDecodeError:
        logger.exception("[EXTRACT] DP Batch %s JSON parse failed", batch_num)
        if finish_reason == "length":
            logger.warning(
                "[EXTRACT] DP Batch %s truncated — consider lowering DEPLOYMENT_BATCH_SIZE", batch_num
            )
    except (OpenAIError, OSError, RuntimeError, ValueError, TypeError, KeyError):
        logger.exception("[EXTRACT] DP Batch %s API error", batch_num)
    return _apply_deployment_points(batch)


def extract_framework_controls(chunks: list, framework_id: str, is_deployment: bool = False) -> list:
    """
    Extract controls from framework document using AI.
    Three-stage extraction:
    1. Extract Control_id, Control_name, Control_description, Section_name
       — done in BATCHES across the document's chunks (see
       EXTRACTION_CHUNK_BATCH_SIZE) so no single LLM call ever has to
       enumerate the full control list at once. This is the fix for the
       "long-list omission" failure mode where a single giant call
       silently drops a cluster of items somewhere in the middle.
    2. Completeness check — re-scan for any control the batched pass
       still missed (second-layer safety net, catches batch-boundary
       edge cases).
    3. Generate Deployment_points for EVERY control (in batches) —
       guaranteed exactly 5 points per control, never 0, never 4/6.
    """
    if not chunks:
        logger.warning("[EXTRACT] No chunks provided")
        return []

    text = " ".join(chunks) if isinstance(chunks, list) else str(chunks)

    structural_rule = """
CRITICAL STRUCTURAL RULE (applies to ANY version/edition of this framework — do not assume a fixed
numbering scheme, and NEVER decide control-vs-heading by counting ID depth/parts):

⚠️ NOTE ON EXAMPLES BELOW: Any ID like "X.Y" or "X.Y.1" used in this rule is a PLACEHOLDER, not a
real clause number. It does NOT refer to any actual section of the document you are about to read.
Even if the document below happens to contain a clause with a similar-looking number, that is pure
coincidence — judge that clause ONLY by reading its own text, never by matching it to a number
used in this instruction.

═══════════════════════════════════════════════════════════════════════════
STEP 0 — FIRST, CHECK WHICH STYLE THIS DOCUMENT ACTUALLY USES (do this before
anything else, by scanning the text itself — never assume, always check):
═══════════════════════════════════════════════════════════════════════════

Some standards (often Annex-style catalogs) print an EXPLICIT, literal label word directly before
each block of text — most commonly the literal words "Objective:" and "Control". Other standards
(plain numbered-clause standards) print NO such labels anywhere.

Scan the text below FIRST and determine which case applies:

TIER 0 — THIS DOCUMENT DOES USE EXPLICIT "Control" / "Objective:" LABELS. If YES:
  - Any ID whose attached text is explicitly labelled "Objective:" is NEVER a control — skip it
    entirely, regardless of how long or requirement-like its wording sounds.
  - Any ID whose attached text is explicitly labelled "Control" IS a control — extract it using
    EXACTLY the ID printed immediately next to/above that specific "Control"-labelled text, never
    the ID of its parent "Objective:" heading.
  - Do NOT extract a parent category ID as its own separate control when "Control"-labelled child
    IDs exist beneath it.
  - Apply this labelling convention CONSISTENTLY across the WHOLE document once detected.
  - Section_name for a "Control"-labelled item is the title of its NEAREST parent heading — strip
    the ID number and the words "Objective:"/"Control" from Section_name.
  - This ID style may be letter-prefixed, numeric, or any other scheme — decide control-vs-not
    purely by the presence of the literal "Control" label, never by the ID's shape.

TIER 1 — THIS DOCUMENT DOES NOT USE "Control"/"Objective:" LABELS. Fall back to the general rule:

Standards of this type organize content in nested numbered headings. Under any given heading you
will find ONE of these:

  (a) ONLY a category/purpose description (sometimes explicitly labelled "Objective:", sometimes
      just a general framing sentence) with NO enforceable requirement of its own — followed by
      one or more DEEPER numbered sub-headings that carry the real requirements.
      -> This heading is NEVER a control, no matter what ID number it has, and no matter how many
         parts its ID has. Example (placeholder only, not a real clause number): a heading
         "X.Y Example heading" has no "shall" text directly under it — it only introduces
         sub-headings "X.Y.1", "X.Y.2" etc. which DO have real requirement text. In that case
         "X.Y" is a heading, NOT a control; "X.Y.1", "X.Y.2" etc. are the controls.

  (b) An actual, enforceable requirement statement directly under it, almost always phrased with
      "shall"/"must"/"should" (e.g. "The organization shall establish, document, implement and
      maintain a quality management system..."), and NOT further split into deeper numbered
      sub-headings for that same requirement.
      -> This IS a control, and this stays true REGARDLESS of how many parts its ID has. Example
         (placeholder only, not a real clause number): "X.Z Example clause" has its own full
         requirement text directly under it (not spread across "X.Z.1", "X.Z.2"...) — so "X.Z" IS
         a control, even though it is a shorter ID than "X.Y.1".

  THE RULE, IN ONE LINE: decide control-vs-heading purely by asking "does THIS ID have its own
  requirement text directly attached to it, or does it only introduce deeper sub-headings that
  carry the real text?" — NEVER by comparing ID depth across different IDs in the document.

  ⚠️ SIBLINGS ARE INDEPENDENT — DO NOT GENERALIZE ACROSS THEM: Clauses at the same numbering depth
  under the same parent (e.g. 4.1, 4.2, 4.3, 4.4 all under parent "4") are structurally INDEPENDENT
  of each other. It is completely normal for SOME siblings in a family to be leaf controls with
  their own text (e.g. 4.1, 4.2, 4.3 each have their own requirement text) while ONE sibling
  (e.g. 4.4) is a pure heading needing fabricated child IDs (4.4.1, 4.4.2). Finding that one
  sibling needs child IDs tells you NOTHING about whether its neighboring siblings also need child
  IDs, and vice versa. You MUST re-read each sibling's own paragraph independently before
  deciding — never assume a pattern found in one clause of a numbered family applies to the rest
  of that family.

  ⚠️ SELF-CHECK BEFORE FINALIZING — WATCH FOR SINGLETON FABRICATED CHILDREN: This is the single
  most common mistake: after drafting your list, scan it specifically for any parent ID (e.g.
  "4.1") that ended up appearing ONLY as one fabricated child ending in ".1" (i.e. you wrote
  "4.1.1") with NO sibling child anywhere else in your list (no "4.1.2", "4.1.3", ...). This
  usually means you saw a NEIGHBORING clause (e.g. "4.4") that genuinely needed multiple child IDs
  ("4.4.1", "4.4.2") and then wrongly copied that same ".1" habit onto a DIFFERENT, unrelated
  parent that actually had complete text of its own. For every such lone ".1" case: go back and
  re-read THAT PARENT'S OWN paragraph in the source text one more time, independently, ignoring
  what you decided for any other clause. If that paragraph already contains a full
  shall/must/should requirement (not merely a lead-in sentence before real sub-headings), you MUST
  output the ID WITHOUT the fabricated ".1" suffix — i.e. output "4.1", not "4.1.1". Only keep a
  ".1" suffix when the source document itself does NOT attach a complete requirement to the parent
  ID directly, and instead only introduces the requirement through an explicitly printed deeper
  sub-heading in the source text.

  ⚠️ THIS SELF-CHECK NEVER OVERRIDES A LITERALLY PRINTED ID: This self-check exists only to catch
  IDs YOU fabricated yourself with no textual basis (you added the ".1" purely by copying a pattern
  from a different, unrelated clause). If the source document text ITSELF explicitly prints a
  deeper heading or ID label (e.g. the text literally contains "4.1.1" as its own printed heading,
  even with siblings like "4.1.2", "4.1.3" nearby, or even standing alone), you MUST keep that ID
  exactly as printed — never strip or alter an ID that genuinely appears in the source text. This
  self-check is about catching your OWN invented IDs, never about second-guessing what the document
  actually prints.

BULLETED/LETTERED SUB-ITEMS ARE NOT SEPARATE CONTROLS: an internal lettered list (a, b, c...) under
one control belongs to that ONE control's description — never invent a new dotted ID level for
each bullet unless the source document itself explicitly prints that deeper numbering as a real
heading.

ID INTEGRITY: A heading whose own text is purely an objective/purpose statement must NEVER have
its ID reused as a Control_id, even if the actual control IDs that follow look faint/truncated due
to OCR. Reconstruct them as <heading_id>.1, <heading_id>.2, ... (APPEND a depth level), never reuse
or increment the heading's own ID at its existing depth.

COMPLETENESS: Do not stop early and do not skip any control just because it looks repetitive —
extract every single one that has its own requirement text, all the way to the end of the text
slice you were given.
"""

    logger.info("[EXTRACT] Starting framework extraction | framework_id=%s", framework_id)
    logger.info("[OPENAI] Client initialized")
    get_openai_client()

    # ------------------------------------------------------------------
    # STAGE 1 — BATCHED extraction.
    #
    # Instead of joining ALL chunks into one giant `text` and making a
    # SINGLE LLM call asking for the entire control list at once (the
    # "long-list omission" failure mode — the model silently drops a
    # contiguous run of items somewhere in the middle of a very long
    # structured list, non-deterministically), the document is split
    # into smaller overlapping batches. Each batch only has to enumerate
    # a much shorter list, so omission has far less room to occur.
    #
    # For short documents (chunk count <= EXTRACTION_CHUNK_BATCH_SIZE),
    # _make_chunk_batches returns exactly ONE batch containing all the
    # text — i.e. behavior is IDENTICAL to the old single-call approach
    # in that case. Nothing changes for small documents.
    #
    # NOTE: Stage 1 (extraction accuracy) is UNCHANGED by this fix —
    # only Stage 2 (deployment points) below was modified.
    # ------------------------------------------------------------------
    batches = _make_chunk_batches(chunks, EXTRACTION_CHUNK_BATCH_SIZE, EXTRACTION_CHUNK_OVERLAP)
    logger.info(
        "[EXTRACT] Stage 1: document split into %s batch(es) (batch_size=%s chunks, overlap=%s chunks)",
        len(batches),
        EXTRACTION_CHUNK_BATCH_SIZE,
        EXTRACTION_CHUNK_OVERLAP,
    )

    controls = _extract_stage1_controls(batches, is_deployment, structural_rule)
    logger.info(
        "[EXTRACT] Stage 1 raw: %s unique candidates extracted across %s batch(es) (deduplicated by Control_id)",
        len(controls),
        len(batches),
    )

    if not controls:
        logger.error("[EXTRACT] Stage 1: no controls extracted from any batch — aborting")
        return []

    controls = _run_completeness_check(text, controls, structural_rule)
    logger.info("[EXTRACT] After completeness check: %s candidates total", len(controls))

    controls = _apply_structural_safety_nets(text, controls)
    controls.sort(key=lambda c: natural_sort_key(str(c.get("Control_id", ""))) if isinstance(c, dict) else [])

    logger.info(
        "[EXTRACT] Stage 2: Generating deployment points in batches of %s (every control gets guaranteed deployment points — explicit verbatim if present, generated if absent)",
        DEPLOYMENT_BATCH_SIZE,
    )

    final_controls = _populate_deployment_points(controls)
    final_controls.sort(
        key=lambda c: natural_sort_key(str(c.get("Control_id", ""))) if isinstance(c, dict) else []
    )

    logger.info(
        "[EXTRACT] Stage 2 complete: %s controls — all deployment points processed cleanly",
        len(final_controls),
    )
    logger.info("[EXTRACT] Complete: %s total controls extracted", len(final_controls))
    return final_controls


def _extract_stage1_controls(batches: list[str], is_deployment: bool, structural_rule: str) -> list:
    all_batch_results = []
    for i, batch_text in enumerate(batches, start=1):
        prompt = build_stage1_prompt(batch_text, is_deployment, structural_rule)
        batch_controls = _run_stage1_call(prompt, f"EXTRACT-STAGE1-batch{i}-of-{len(batches)}")
        logger.info(
            "[EXTRACT] Stage 1 batch %s/%s: %s candidate(s) | IDs: %s",
            i,
            len(batches),
            len(batch_controls),
            [str(c.get("Control_id", "")) for c in batch_controls if isinstance(c, dict)],
        )
        all_batch_results.append(batch_controls)
    return _merge_by_control_id(*all_batch_results)


def _apply_structural_safety_nets(text: str, controls: list) -> list:
    controls = drop_ids_with_whitespace(controls)
    logger.info("[EXTRACT] After whitespace-ID safety net: %s candidates total", len(controls))

    is_label_based_doc = detect_label_based_document(text)
    is_annex_style_doc = detect_annex_style_document(text)

    if is_label_based_doc:
        verify_against_control_labels(text, controls)

    if is_annex_style_doc:
        controls = restrict_to_letter_prefixed_catalog(controls)
        logger.info("[EXTRACT] After annex-catalog safety net: %s candidates total", len(controls))

    if not is_annex_style_doc and not is_label_based_doc:
        controls = drop_ids_not_in_document_body(text, controls)
        logger.info("[EXTRACT] After body-heading check: %s candidates total", len(controls))

    controls = drop_parent_prefix_duplicates(controls)
    controls = fix_flattened_category_ids(controls)
    controls = flag_singleton_fabricated_children(controls)
    logger.info("[EXTRACT] After structural filters: %s controls", len(controls))

    if not is_annex_style_doc and not is_label_based_doc:
        controls = fill_missing_clause_controls(text, controls)
        logger.info(
            "[EXTRACT] After deterministic clause-anchor safety net: %s controls total", len(controls)
        )

    return controls


def _populate_deployment_points(controls: list) -> list:
    final_controls = []
    total_dp_batches = (len(controls) + DEPLOYMENT_BATCH_SIZE - 1) // DEPLOYMENT_BATCH_SIZE
    for batch_idx in range(0, len(controls), DEPLOYMENT_BATCH_SIZE):
        batch = controls[batch_idx : batch_idx + DEPLOYMENT_BATCH_SIZE]
        batch_num = batch_idx // DEPLOYMENT_BATCH_SIZE + 1
        batch_ids = [str(c.get("Control_id", "")) for c in batch]
        logger.info(
            "[EXTRACT] DP Batch %s/%s: %s controls | IDs: %s",
            batch_num,
            total_dp_batches,
            len(batch),
            batch_ids,
        )
        final_controls.extend(_run_stage2_batch(batch, batch_num))
    return final_controls


def _run_deployment_batch(batch_text: str, batch_num: int, total_batches: int) -> list:
    prompt = f"""You are a strict JSON generator.
Analyze the following structured deployment document and extract all controls exactly as they are defined in this text slice.

Each control in the document follows this structure:
1. A heading containing an ID and name (e.g., '4.1 — general requirements' or 'A.5.1 — policies for information security').
2. A 'Description:' block containing the requirement text.
3. A 'Deployment Points' section or table containing DP items/bullet points (e.g. table rows with DP-001, DP-002... or lines starting with '•', '-').

CRITICAL RULES FOR DEPLOYMENT POINTS:
1. EXPLICIT DP EXTRACTION: If explicit Deployment Points (DPs) — such as a DP table with DP IDs like DP-001, DP-002, or explicit bullet points/lists — exist under the control in the document, extract those EXACT Deployment Points verbatim into Deployment_points. Do NOT rephrase, alter, or rewrite the sentences under any circumstance.
2. GENERATION FALLBACK: If explicit Deployment Points do NOT exist under a control in the document, generate 5 high-quality, sensible deployment points for that control based on its Name and general best practices.

Your task:
1. Identify each control heading. Extract the ID as Control_id and the text after dash/separator as Control_name.
2. Extract the text after 'Description:' as Control_description.
3. Extract or generate all deployment points as numbered lines under Deployment_points.
4. For Section_name, identify the nearest parent heading and strip IDs or numbering.

Use JSON list ONLY:
[{{\"Control_id\":\"\",\"Control_name\":\"\",\"Control_description\":\"\",\"Section_name\":\"\",\"Deployment_points\":\"1. DP-001: ...\\n2. DP-002: ...\\n3. ...\\n4. ...\\n5. ...\"}}]

TEXT:
{batch_text}

Return ONLY JSON. No markdown. No text outside JSON."""
    t_start = datetime.now(UTC)
    try:
        logger.info("[DEPLOYMENT-EXTRACT] Processing batch %s/%s...", batch_num, total_batches)
        response = get_openai_client().chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role": "user", "content": prompt}],
            temperature=0,
            max_tokens=CONTROL_EXTRACTION_MAX_TOKENS,
            timeout=3600,
        )
        elapsed = (datetime.now(UTC) - t_start).total_seconds()
        _log_llm_call(f"DEPLOYMENT-EXTRACT-BATCH{batch_num}", response, elapsed)
        raw_content = (response.choices[0].message.content or "").strip()
        if raw_content.startswith("```"):
            raw_content = re.sub(r"^```(?:json)?\n?", "", raw_content)
            raw_content = re.sub(r"\n?```$", "", raw_content)
            raw_content = raw_content.strip()

        try:
            batch_controls = json.loads(raw_content)
        except json.JSONDecodeError:
            logger.warning(
                "[DEPLOYMENT-EXTRACT] Batch %s direct json.loads failed, salvaging array...", batch_num
            )
            batch_controls = _salvage_json_array(raw_content)

        if isinstance(batch_controls, list):
            logger.info(
                "[DEPLOYMENT-EXTRACT] Batch %s/%s parsed: %s controls",
                batch_num,
                total_batches,
                len(batch_controls),
            )
            return batch_controls
        return []
    except json.JSONDecodeError:
        logger.exception("[DEPLOYMENT-EXTRACT] Batch %s JSON decode failed", batch_num)
    except (OpenAIError, OSError, RuntimeError, ValueError, TypeError, KeyError):
        logger.exception("[DEPLOYMENT-EXTRACT] Batch %s OpenAI API error", batch_num)
    return []


def extract_deployment_controls(chunks: list) -> list:
    """
    Extract deployment controls from deployment documents/frameworks using AI.
    Specifically designed to parse pre-structured deployment frameworks containing
    headings, descriptions, and deployment points directly from the document.
    Uses overlapping batching to prevent API token limit truncation on large documents.
    """
    if not chunks:
        logger.warning("[DEPLOYMENT-EXTRACT] No chunks provided")
        return []

    # Mechanical overlapping batch splitting to prevent OpenAI token limit issues on large documents
    batches = _make_chunk_batches(chunks, EXTRACTION_CHUNK_BATCH_SIZE, EXTRACTION_CHUNK_OVERLAP)
    logger.info(
        "[DEPLOYMENT-EXTRACT] Document split into %s batch(es) (batch_size=%s chunks, overlap=%s chunks)",
        len(batches),
        EXTRACTION_CHUNK_BATCH_SIZE,
        EXTRACTION_CHUNK_OVERLAP,
    )

    all_batch_results = []
    for i, batch_text in enumerate(batches, start=1):
        all_batch_results.append(_run_deployment_batch(batch_text, i, len(batches)))

    # Merge extracted controls across all batches, deduplicating by Control_id
    controls = _merge_by_control_id(*all_batch_results)
    logger.info("[DEPLOYMENT-EXTRACT] Total unique candidates extracted across batches: %s", len(controls))

    # Clean and validate deployment points for each control using _validate_deployment_points
    final_controls = []
    for ctrl in controls:
        if isinstance(ctrl, dict):
            c_name = str(ctrl.get("Control_name", "")).strip()
            raw_dp = ctrl.get("Deployment_points", "")

            # Enforce exactly 5 points
            ctrl["Deployment_points"] = _validate_deployment_points(raw_dp, c_name)
            final_controls.append(ctrl)

    # Sort naturally by Control_id
    final_controls.sort(
        key=lambda c: natural_sort_key(str(c.get("Control_id", ""))) if isinstance(c, dict) else []
    )
    logger.info("[DEPLOYMENT-EXTRACT] Saved and sorted total: %s controls", len(final_controls))
    return final_controls
