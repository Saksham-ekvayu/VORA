"""Prompt templates for Stage-1, completeness, and Stage-2 control extraction."""

from __future__ import annotations

import json


def build_completeness_prompt(text: str, seen_ids: set[str], structural_rule: str, schema_fields: str) -> str:
    existing_ids_str = ", ".join(sorted(seen_ids))
    return f"""You are auditing a compliance-control extraction for COMPLETENESS — checking
whether anything was missed, not re-doing the extraction from scratch.
{structural_rule}

Below is the SAME source text, and the list of Control_ids ALREADY extracted from it so far.

ALREADY EXTRACTED IDs ({len(seen_ids)} total):
{existing_ids_str}

YOUR TASK: Re-scan the ENTIRE text below, start to finish, and find any control whose ID is NOT
already in the list above. Pay special attention to runs of closely-numbered siblings — e.g. if
"5.6.1" and "5.6.3" are in the list but "5.6.2" is not, that is very likely a missed control; check
the text for it specifically. Apply the exact same rules as before to decide whether something is a
control (its own requirement text, phrased with "shall"/"must"/"should", directly attached to that
ID) versus a heading (no own requirement text, only introduces deeper sub-headings).

Do NOT re-list anything already in the "ALREADY EXTRACTED" list above — return ONLY items that are
genuinely missing. If, after careful re-scanning, nothing is missing, return an empty JSON list: []

Use JSON list ONLY, same schema as before:
[{schema_fields}]

TEXT:
{text}

Return ONLY JSON. No markdown. No text outside JSON."""


def build_stage1_prompt(batch_text: str, is_deployment: bool, structural_rule: str) -> str:
    """
    Build the Stage-1 extraction prompt for a given slice of document text.
    Used identically for every batch, so every batch is judged by exactly
    the same TIER 0 / TIER 1 structural rules as the old single-call
    version used for the whole document.
    """
    if is_deployment:
        return f"""You are a strict JSON generator extracting from compliance/management-system standards.
Extract ALL compliance controls, policy statements, procedures, and key directives from the following text.
Do NOT skip ANY important directive.
{structural_rule}

Rules for Control IDs and Section IDs:
1. If explicit Section and Control IDs exist in the document text, you MUST extract and use them EXACTLY as they appear — whether numeric, letter-prefixed, or any other scheme. Do NOT reject an ID because it is numeric-only or letter-only.
2. If the document does NOT contain explicit IDs, generate them sequentially starting strictly from A.1.
3. Control IDs MUST be based on their Section ID (e.g. section A.1 → controls A.1.1, A.1.2...).
4. NEVER invent or generate IDs not explicitly shown when explicit IDs already exist in the text.
5. If this document uses explicit "Control"/"Objective:" labels (TIER 0 above), ONLY extract items literally labelled "Control". Otherwise apply TIER 1.
6. EXPLICIT DEPLOYMENT POINTS (DPs): If explicit Deployment Points — such as a table with columns 'DP' and 'Name' or DP IDs like DP-001, DP-002, or explicit bullet points/lists under the control — exist in the text, extract those EXACT Deployment Points verbatim into Deployment_points. Do NOT rephrase, alter, or rewrite the sentences under any circumstance. If no explicit DPs exist in the text for a control, leave Deployment_points as "".

Extract the NAME and detailed DESCRIPTION for each item.

For Section_name: Extract the EXACT section/category heading this item belongs to, without IDs or numbering.

NOTE: The text below may be a PARTIAL slice of a larger document (extraction is done in batches for
reliability on long documents). Extract everything that qualifies as a control WITHIN this slice —
do not worry about controls that might belong to text outside this slice.

Use JSON list ONLY:
[{{\"Control_id\": \"\",\"Control_name\": \"\",\"Control_type\":\"\",\"Control_description\": \"\",\"Section_name\": \"\",\"Deployment_points\": \"\"}}]

TEXT:
{batch_text}

Return ONLY JSON. No markdown. No text outside JSON."""
    return f"""You are a strict JSON generator extracting from compliance/management-system standards.
Extract ALL compliance controls from the following text.
{structural_rule}

EXTRACT ONLY if all three are present: an ID (numeric or letter-prefixed), a NAME/heading, and an actual
CONTROL requirement (not just an Objective/purpose statement) with wording like "shall"/"must"/"should"
attached DIRECTLY to that ID.

Rules for Control IDs and Section IDs:
1. If explicit Section and Control IDs exist in the document text, you MUST extract and use them EXACTLY as they appear — numeric, letter-prefixed, or any other scheme, and regardless of ID depth relative to other controls in the same document.
2. Section/Category headings (e.g. "A.5", "A.6", "A.7", "A.8" or "Clause 5", "Clause 6") are container headings ONLY. NEVER extract section/category headings as controls, and NEVER pair a control description paragraph with a section heading.
3. Control IDs MUST be based on their Section ID.
4. NEVER invent or generate IDs not explicitly shown when explicit IDs already exist in the text.
5. CRITICAL EXACT DESCRIPTION PAIRING: Each Control_id MUST be paired strictly with its OWN description text printed directly beneath/beside that specific Control_id and Control_name in the document.
   - Match each Control_id to the requirement text that immediately follows that specific Control_id and Control_name.
   - Container headings (like "A.5", "A.6", "Clause 5", "Clause 6") carry NO control description of their own; do NOT assign any control text to a container heading.
   - NEVER shift descriptions by +1 or -1 between adjacent control IDs under any circumstance. If a text slice starts with a trailing sentence fragment from a previous page, ignore that trailing fragment — do NOT attach it to the next control ID.
6. EXPLICIT DEPLOYMENT POINTS (DPs): If explicit Deployment Points — such as a table with columns 'DP' and 'Name' or DP IDs like DP-001, DP-002, or explicit bullet points/lists under the control — exist in the text, extract those EXACT Deployment Points verbatim into Deployment_points. Do NOT rephrase, alter, or rewrite the sentences under any circumstance. If no explicit DPs exist in the text for a control, leave Deployment_points as "".

For Section_name: Extract the EXACT section heading, NOT the ID. When TIER 0 applies, use the nearest parent heading's title.

NOTE: The text below may be a PARTIAL slice of a larger document (extraction is done in batches for
reliability on long documents). Extract everything that qualifies as a control WITHIN this slice —
do not worry about controls that might belong to text outside this slice.

Use JSON list ONLY:
[{{\"Control_id\": \"\",\"Control_name\": \"\",\"Control_type\":\"\",\"Control_description\": \"\",\"Section_name\": \"\",\"Deployment_points\": \"\"}}]

TEXT:
{batch_text}

Return ONLY JSON. No markdown. No text outside JSON."""


def build_stage2_prompt(batch: list) -> str:
    return f"""You are an analyser of framework controls.

CRITICAL RULES (no exceptions):
- EVERY control MUST have EXACTLY 5 deployment points. NOT 4, NOT 6, NEVER empty.
- If the control description is vague, short, or minimal, you MUST still generate 5
  sensible, generic deployment points based on the control's NAME and general best
  practice for that type of control. Do NOT return an empty string under any circumstance.

Deployment points must describe:
- How to implement this control based on what the document says (or general best
  practice if the description lacks detail)
- Specific actions/steps required
- How to operationalize it
- Important implementation details

Every point must be numbered: 1. 2. 3. 4. 5.
Store all 5 points as a SINGLE string with newlines between them.

IMPORTANT: Keep Section_name exactly as provided. Do NOT change it.

Input JSON:
{json.dumps(batch)}

Add Deployment_points field to each control (a string with EXACTLY 5 numbered points).
Use JSON list ONLY:
[{{"Control_id": "","Control_name":"","Control_type":"","Control_description": "","Section_name": "","Deployment_points": "1. ...\\n2. ...\\n3. ...\\n4. ...\\n5. ..."}}]

Return ONLY JSON. No markdown."""
