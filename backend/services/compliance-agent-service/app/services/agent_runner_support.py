"""Model, text-extraction, and LLM helpers for compliance evaluation."""

import asyncio
import json
import logging
import math
import os
import re
from dataclasses import dataclass
from functools import lru_cache
from typing import Any

import pymupdf
from docx import Document
from openai import AsyncOpenAI, OpenAIError
from sentence_transformers import CrossEncoder, SentenceTransformer, util
from vora_shared.config import get_settings

logger = logging.getLogger(__name__)

PERCENTAGE_SCALE = 100.0

ZERO_SCORE = 0.0

EPSILON = 1e-9

STALE_EXTRACTION_AGE_SEC = 600.0

RERANK_TOP_K = 5

RERANK_MIN_BI_PCT = 30.0

SIGMOID_CLAMP = 50.0

RAW_CHUNK_MIN_CHARS = 15

DESC_CHUNK_MIN_CHARS = 25

DESC_WINDOW_CHARS = 260

DESC_WINDOW_STEP = 180

LLM_SNIPPET_MAX_CHARS = 950

LLM_DYNAMIC_CHAR_BUDGET = 1400

LLM_CONTEXT_EXCERPT_CHARS = 800

LLM_EXCERPT_LEAD_CHARS = 250

DB_SAVE_BATCH_SIZE = 15

_MODEL_CACHE: dict[str, Any] = {"embed": None, "cross_encoder": None}

_ce_lock = asyncio.Lock()


def _load_hf_model_local_first(model_cls: Any, model_name: str) -> Any:
    """Load cached HuggingFace model offline first to avoid 20s DNS timeouts, with online fallback."""
    try:
        return model_cls(model_name, local_files_only=True)
    except OSError:
        return model_cls(model_name)


def get_embed_model():
    if _MODEL_CACHE["embed"] is None:
        try:
            settings = get_settings()
            model_name = getattr(settings, "sentence_transformer_model", "all-MiniLM-L6-v2")
            logger.info("Loading embedding model: %s", model_name)
            _MODEL_CACHE["embed"] = _load_hf_model_local_first(SentenceTransformer, model_name)
        except (OSError, RuntimeError, ValueError, TypeError, ImportError):
            logger.exception("Failed to load sentence-transformers model")
            raise
    return _MODEL_CACHE["embed"]


async def get_cross_encoder_model():
    """Lazy-load CrossEncoder reranker from .env; return None if unavailable."""
    if _MODEL_CACHE["cross_encoder"] is not None:
        return _MODEL_CACHE["cross_encoder"]

    async with _ce_lock:
        if _MODEL_CACHE["cross_encoder"] is not None:
            return _MODEL_CACHE["cross_encoder"]
        try:
            model_name = get_settings().cross_encoder_model
            _MODEL_CACHE["cross_encoder"] = await asyncio.to_thread(
                _load_hf_model_local_first, CrossEncoder, model_name
            )
            logger.info("Loaded cross-encoder model: %s", model_name)
        except (OSError, RuntimeError, ValueError, TypeError, ImportError) as exc:
            logger.warning("cross-encoder unavailable, using bi-encoder only: %s", exc)
            _MODEL_CACHE["cross_encoder"] = None
    return _MODEL_CACHE["cross_encoder"]


def _sigmoid_pct(logit: float) -> float:
    clamped = max(-SIGMOID_CLAMP, min(SIGMOID_CLAMP, float(logit)))
    return (1.0 / (1.0 + math.exp(-clamped))) * PERCENTAGE_SCALE


async def rerank_candidates_pct(
    dp_text: str,
    candidates: list[tuple[float, int]],
    texts: list[str],
    always_rerank: bool = True,
) -> tuple[float, int]:
    """Rerank top Bi-Encoder candidates with CrossEncoder, taking max(bi, ce) per pair."""
    if not candidates:
        return 0.0, -1
    top_bi = candidates[0][0]
    if not always_rerank and top_bi < RERANK_MIN_BI_PCT:
        return candidates[0]
    ce_model = await get_cross_encoder_model()
    if ce_model is None:
        return candidates[0]
    try:
        pairs = [(dp_text, texts[idx]) for _, idx in candidates]
        logits = await asyncio.to_thread(
            ce_model.predict, pairs, batch_size=len(pairs), show_progress_bar=False
        )
        rescored = [
            (round(max(bi_sc, _sigmoid_pct(float(logit))), 2), idx)
            for (bi_sc, idx), logit in zip(candidates, logits, strict=False)
        ]
        rescored.sort(key=lambda item: item[0], reverse=True)
        return rescored[0]
    except (OSError, RuntimeError, ValueError, TypeError, IndexError, AttributeError) as exc:
        logger.warning("[COMPLIANCE-TASK] Cross-encoder predict failed (%s); keeping bi-encoder.", exc)
        return candidates[0]


def _extract_pdf_text(file_path: str) -> str:
    doc = pymupdf.open(file_path)
    try:
        return "".join(doc[i].get_text() or "" for i in range(doc.page_count))
    finally:
        doc.close()


def _extract_docx_text(file_path: str) -> str:
    doc = Document(file_path)
    paragraphs = [para.text.strip() for para in doc.paragraphs if para.text.strip()]
    for table in doc.tables:
        for row in table.rows:
            paragraphs.extend(cell.text.strip() for cell in row.cells if cell.text.strip())
    return "\n".join(paragraphs)


def _extract_plain_text(file_path: str) -> str:
    with open(file_path, "r", encoding="utf-8", errors="ignore") as file:
        return file.read()


def extract_text_from_file(file_path: str) -> str:
    """Extract all text from PDF, DOCX, or text files."""
    if not file_path or not os.path.exists(file_path):
        logger.error("[EXTRACT-TEXT] File path does not exist: %s", file_path)
        return ""

    ext = os.path.splitext(file_path)[1].lower()
    logger.info("[EXTRACT-TEXT] Extracting text from %s (extension: %s)", file_path, ext)
    extractors = {
        ".pdf": _extract_pdf_text,
        ".docx": _extract_docx_text,
        ".doc": _extract_docx_text,
        ".txt": _extract_plain_text,
        ".log": _extract_plain_text,
        ".csv": _extract_plain_text,
        ".json": _extract_plain_text,
    }
    extractor = extractors.get(ext)
    if not extractor:
        logger.error("[EXTRACT-TEXT] Unsupported file extension: %s", ext)
        return ""
    try:
        return extractor(file_path).strip()
    except (OSError, RuntimeError, ValueError, TypeError, KeyError, AttributeError):
        logger.exception("[EXTRACT-TEXT] Failed to extract text from %s", file_path)
        return ""


async def compute_similarity_async(text: str, dp_text: str) -> float:
    """Compute similarity asynchronously by running encoder in a background thread."""
    try:
        model = get_embed_model()
        emb1 = await asyncio.to_thread(model.encode, text, convert_to_tensor=True, show_progress_bar=False)
        emb2 = await asyncio.to_thread(model.encode, dp_text, convert_to_tensor=True, show_progress_bar=False)
        score = round(util.cos_sim(emb1, emb2).item() * 100, 2)
        logger.debug("[SIMILARITY-ASYNC] Computed score: %s%%", score)
        return score
    except (OSError, RuntimeError, ValueError, TypeError):
        logger.exception("Failed to compute similarity asynchronously")
        return 0.0


def compute_dp_compliance_score(status: str, similarity: float, config: dict[str, Any]) -> float:
    """Compute dynamic 0..100 DP compliance score from .env thresholds and verification status."""
    sim_val = max(ZERO_SCORE, min(PERCENTAGE_SCALE, float(similarity or ZERO_SCORE)))
    if status == "not-assessed":
        return ZERO_SCORE

    score_high = float(config.get("score_high", 0.95))
    score_medium = float(config.get("score_medium", 0.75))
    score_very_low = float(config.get("score_very_low", 0.30))

    if status != "compliant":
        return round((sim_val / PERCENTAGE_SCALE) * (score_very_low * PERCENTAGE_SCALE), 2)

    sim_full = score_high * PERCENTAGE_SCALE
    if sim_val >= sim_full:
        return PERCENTAGE_SCALE

    sim_medium = float(config.get("sim_medium", 60.0))
    band_min = ((score_high + score_medium) / 2.0) * PERCENTAGE_SCALE
    band_max = score_high * PERCENTAGE_SCALE
    ratio = max(ZERO_SCORE, min(1.0, (sim_val - sim_medium) / max(EPSILON, sim_full - sim_medium)))
    return round(band_min + ratio * (band_max - band_min), 2)


@dataclass(frozen=True)
class RecommendationOptions:
    relevant: bool = True
    similarity: float = 0.0
    sim_high: float | None = None
    sim_medium: float | None = None
    sim_low: float | None = None
    sim_full: float | None = None


def _resolve_sim_thresholds(options: RecommendationOptions) -> tuple[float, float, float, float]:
    settings = get_settings()
    return (
        options.sim_high if options.sim_high is not None else settings.compliance_sim_high,
        options.sim_medium if options.sim_medium is not None else settings.compliance_sim_medium,
        options.sim_low if options.sim_low is not None else settings.compliance_sim_low,
        (
            options.sim_full
            if options.sim_full is not None
            else (settings.compliance_score_high * PERCENTAGE_SCALE)
        ),
    )


def _insufficient_evidence_recommendation(sim_val: float, dp_text: str, reason: str, med_thr: float) -> str:
    """Build actionable recommendation for missing or unverified compliance evidence."""
    if sim_val < EPSILON or not reason or "No matching evidence" in reason:
        return (
            f"ACTION REQUIRED ({sim_val:.1f}% Match): No matching evidence found in document(s) for requirement '{dp_text}'. "
            f"Action: Create, approve, and deploy policy documentation for '{dp_text}'."
        )
    if sim_val >= med_thr:
        return (
            f"ACTION REQUIRED ({sim_val:.1f}% Match - Evidence Not Verified): Document mentions related topic for '{dp_text}', "
            f"but compliance verification failed. Reason: {reason}. "
            f"Action: Explicitly document and implement control requirements for '{dp_text}'."
        )
    return (
        f"ACTION REQUIRED ({sim_val:.1f}% Match - Weak Alignment): Insufficient evidence found for requirement '{dp_text}'. "
        f"Reason: {reason}. "
        f"Action: Draft and implement operational procedures to satisfy '{dp_text}'."
    )


def generate_recommendation(
    confidence: str,
    dp_text: str,
    reason: str,
    options: RecommendationOptions | None = None,
) -> str:
    """Generate actionable recommendations dynamically from match percentage, verification, and .env thresholds."""
    options = options or RecommendationOptions()
    high_thr, med_thr, low_thr, full_thr = _resolve_sim_thresholds(options)
    confidence = (confidence or "low").lower().strip()
    sim_val = float(options.similarity or ZERO_SCORE)

    if not options.relevant or sim_val < low_thr:
        return _insufficient_evidence_recommendation(sim_val, dp_text, reason, med_thr)

    if sim_val >= full_thr:
        return (
            f"FULLY COMPLIANT ({sim_val:.1f}% Match): The deployment point '{dp_text}' is fully satisfied and documented in the policy framework. "
            f"Action: Maintain operational standards and include in periodic audit reviews."
        )

    if sim_val >= high_thr or confidence == "high":
        return (
            f"STRONG ALIGNMENT ({sim_val:.1f}% Match): Strong alignment found for '{dp_text}'. "
            f"Reason: {reason}. "
            f"Action: Maintain operational compliance and include in regular audit schedules."
        )

    if sim_val >= med_thr or confidence == "medium":
        return (
            f"PARTIAL ALIGNMENT ({sim_val:.1f}% Match): Partial evidence found for '{dp_text}'. "
            f"Reason: {reason}. "
            f"Action: Update policy documentation to explicitly cover missing aspects of '{dp_text}'."
        )
    return (
        f"CONDITIONAL ALIGNMENT ({sim_val:.1f}% Match): Weak alignment detected for '{dp_text}'. "
        f"Reason: {reason}. "
        f"Action: Escalate to compliance officer to review gap and update operational documentation for '{dp_text}'."
    )


def _map_iso27001_agent(control_id: str) -> str | None:
    prefix_agents = {
        "A.5": "Organizational Controls Agent",
        "A.6": "People Controls Agent",
        "A.7": "Physical Controls Agent",
    }
    for prefix, agent in prefix_agents.items():
        if control_id.startswith(prefix):
            return agent
    groups = {
        "Access Control Agent": ("A.8.2", "A.8.3", "A.8.4", "A.8.5", "A.8.18"),
        "Logging & Monitoring Agent": ("A.8.9", "A.8.10", "A.8.15", "A.8.16"),
        "Network Security Agent": ("A.8.20", "A.8.21", "A.8.22"),
        "Secure Development Agent": ("A.8.25", "A.8.26", "A.8.27", "A.8.28"),
    }
    if control_id.startswith("A.8"):
        for agent, controls in groups.items():
            if any(control_id.startswith(control) for control in controls):
                return agent
        return "Technical Controls Agent"
    return None


def _map_iso9001_agent(control_id: str) -> str | None:
    prefix_agents = (
        (("5", "A.5"), "Leadership Agent"),
        (("6", "A.6"), "Planning Agent"),
        (("7", "A.7"), "Support & Resources Agent"),
        (("8", "A.8"), "Operational Controls Agent"),
        (("9", "A.9"), "Performance Evaluation Agent"),
    )
    for prefixes, agent in prefix_agents:
        if control_id.startswith(prefixes):
            return agent
    return None


def _map_keyword_agent(control_id: str) -> str:
    keyword_agents = (
        (("access", "auth"), "Access Control Agent"),
        (("log", "monitor"), "Logging & Monitoring Agent"),
        (("change", "patch"), "Change Management Agent"),
        (("incident", "breach"), "Incident Response Agent"),
    )
    control_lower = control_id.lower()
    for keywords, agent in keyword_agents:
        if any(keyword in control_lower for keyword in keywords):
            return agent
    return "General Compliance Agent"


def get_agent_name_for_control(control_id: str, framework_code: str | None) -> str:
    """Dynamically map controls to specific compliance sub-agents."""
    normalized_id = str(control_id).upper().strip()
    framework = str(framework_code or "").lower().strip()
    if "27001" in framework:
        return _map_iso27001_agent(normalized_id) or _map_keyword_agent(normalized_id)
    if "9001" in framework:
        return _map_iso9001_agent(normalized_id) or _map_keyword_agent(normalized_id)
    return _map_keyword_agent(normalized_id)


@dataclass(frozen=True)
class LLMControlContext:
    control_id: str
    control_name: str
    control_description: str
    deployment_point: str
    agent_name: str


@dataclass(frozen=True)
class LLMAnalysisRequest:
    openai_key: str
    openai_base: str | None
    model_name: str | None
    text: str
    control: LLMControlContext


@lru_cache(maxsize=8)
def _get_llm_client(openai_key: str, openai_base: str | None) -> AsyncOpenAI:
    """Reuse persistent AsyncOpenAI HTTP pools instead of creating a client per DP."""
    return AsyncOpenAI(
        api_key=openai_key or "dummy-key",
        base_url=openai_base if openai_base else None,
    )


async def analyze_with_llm_async(request: LLMAnalysisRequest) -> dict[str, Any]:
    """Call OpenAI or custom local LLM asynchronously to check if the text satisfies the deployment point."""
    target_model = request.model_name or "gpt-4o-mini"
    base_url_log = request.openai_base or "https://api.openai.com/v1"
    control = request.control

    logger.debug("--------------------------------------------------------------------------------")
    logger.debug("[LLM-ASYNC] [START] Request to Model: '%s' | API Base: '%s'", target_model, base_url_log)
    logger.debug(
        "[LLM-ASYNC] [REQUEST] Control: %s ('%s') | Agent: '%s'",
        control.control_id,
        control.control_name,
        control.agent_name,
    )
    logger.debug("[LLM-ASYNC] [REQUEST] Deployment Point: '%s'", control.deployment_point)
    logger.debug(
        "[LLM-ASYNC] [REQUEST] Matched Evidence Length: %s chars | Snippet: '%s...'",
        len(request.text),
        request.text[:150],
    )
    logger.debug("--------------------------------------------------------------------------------")

    try:
        client = _get_llm_client(request.openai_key, request.openai_base)

        system_prompt = (
            f"You are the {control.agent_name}, responsible for evaluating compliance. "
            "Evaluate if the deployment point is satisfied by the document evidence and provide an appropriate recommendation. "
            "Return only valid JSON."
        )
        snippet_budget = max(
            350,
            min(
                LLM_SNIPPET_MAX_CHARS,
                LLM_DYNAMIC_CHAR_BUDGET
                - len(control.control_name)
                - len(control.control_description)
                - len(control.deployment_point),
            ),
        )
        user_prompt = f"""
You are a strict compliance evaluator.

Your job is to decide whether the document satisfies the given control and deployment point.

Return ONLY valid JSON.

Schema:
{{
 "agent_name": "string",
 "relevant": true or false,
 "reason": "string",
 "confidence": "high" | "medium" | "low",
 "recommendation": "string"
}}

Decision Rules:
1. Mark "relevant": true ONLY if the document CLEARLY contains evidence matching the deployment point.
2. If the match is partial, vague, or indirect → relevant = false
3. Do NOT assume or infer missing information
4. Be conservative — false positive is worse than false negative
5. In "reason", cite ONLY facts explicitly stated in Document (Snippet); never claim details from Deployment Point exist unless literally present in the snippet

Confidence Rules:
high → strong, explicit match
medium → partial but reasonable match
low → weak or unclear match

Recommendation Rules:
1. Provide a custom, actionable recommendation in the "recommendation" field.
2. If relevant = true, write: "STRONG ALIGNMENT: [actionable maintenance steps or immediate deployment steps for {control.deployment_point}]."
3. If relevant = false, write: "ACTION REQUIRED: [steps to document or implement the required controls to satisfy the {control.deployment_point} requirement]."

Strict Rules:
Return ONLY JSON
No explanation outside JSON
No markdown
All fields must be present

---

Control Name:
{control.control_name}

Control Description:
{control.control_description}

Deployment Point:
{control.deployment_point}

Document (Snippet):
{request.text[:snippet_budget]}
"""
        requested_max_tokens = 200

        logger.debug("[LLM-ASYNC] [SENDING] Dispatching request payload to model '%s'...", target_model)
        resp = await client.chat.completions.create(
            model=target_model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            temperature=0,
            max_tokens=requested_max_tokens,
            response_format={"type": "json_object"},
        )

        content = resp.choices[0].message.content or ""
        raw_output = content.strip()
        logger.debug("[LLM-ASYNC] [RESPONSE] Received raw text output: '%s'", raw_output)

        # Pre-process raw output in case Qwen/local model wraps it in markdown backticks
        cleaned = raw_output
        if cleaned.startswith("```"):
            logger.debug("[LLM-ASYNC] [PARSING] Stripping markdown wrapper from response...")
            cleaned = re.sub(r"^```(?:json)?\n", "", cleaned)
            cleaned = re.sub(r"\n```$", "", cleaned)
            cleaned = cleaned.strip()

        try:
            data = json.loads(cleaned)
            logger.debug(
                "[LLM-ASYNC] [SUCCESS] Parsed output: relevant=%s | agent='%s' | reason='%s'",
                data.get("relevant"),
                data.get("agent_name"),
                data.get("reason"),
            )
            return data
        except json.JSONDecodeError:
            logger.exception(
                "[LLM-ASYNC] [PARSE-ERROR] Failed to parse JSON from cleaned string. Cleaned string: '%s'",
                cleaned,
            )
            raise

    except (OpenAIError, OSError, RuntimeError, ValueError, TypeError, KeyError) as e:
        logger.exception("[LLM-ASYNC] [ERROR] LLM analysis failed for control %s", control.control_id)
        return {
            "agent_name": control.agent_name,
            "relevant": False,
            "reason": f"Fallback: LLM analysis failed ({e!s})",
            "confidence": "low",
        }
