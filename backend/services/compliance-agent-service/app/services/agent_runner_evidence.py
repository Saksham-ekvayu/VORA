"""Evidence loading and semantic matching helpers for compliance evaluation."""

import asyncio
import logging
import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from sentence_transformers import util
from sqlalchemy import select
from vora_shared.config import get_settings
from vora_shared.file_storage import UPLOAD_BASE_PATH
from vora_shared.models import DeploymentDocument, DocumentExtraction

from app.services.agent_runner_support import (
    DESC_CHUNK_MIN_CHARS,
    DESC_WINDOW_CHARS,
    DESC_WINDOW_STEP,
    LLM_SNIPPET_MAX_CHARS,
    PERCENTAGE_SCALE,
    RAW_CHUNK_MIN_CHARS,
    RERANK_TOP_K,
    compute_similarity_async,
    extract_text_from_file,
    get_embed_model,
    rerank_candidates_pct,
)

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class CandidateScoringOptions:
    indices: list[int] | None = None
    target_embedding: Any = None
    always_rerank: bool = True


@dataclass(frozen=True)
class EvidenceSearchRequest:
    contexts: list
    deployment_point_id: str
    deployment_point: str
    control_id: str
    similarity_low: float | None = None
    semantic_similarity_min: float | None = None
    target_embedding: Any = None


@dataclass
class EvidenceCandidatePools:
    control_id: str
    target_embedding: Any
    control_candidates: list[tuple[float, dict[str, Any]]] = field(default_factory=list)
    global_candidates: list[tuple[float, dict[str, Any]]] = field(default_factory=list)
    raw_documents: list[tuple[str, Any, dict[str, str | None]]] = field(default_factory=list)


async def resolve_deployment_document(session, dd_id: str):
    dd = await session.get(DeploymentDocument, dd_id)
    if dd:
        return dd
    extraction = await session.get(DocumentExtraction, dd_id)
    if not extraction or not extraction.fileHash:
        return None
    all_dds = (await session.execute(select(DeploymentDocument))).scalars().all()
    for candidate in all_dds:
        if candidate.document and candidate.document.get("fileHash") == extraction.fileHash:
            logger.info(
                "[COMPLIANCE-TASK] Resolved DocumentExtraction '%s' to DeploymentDocument '%s' via fileHash '%s'",
                dd_id,
                candidate.id,
                extraction.fileHash,
            )
            return candidate
    return None


def _file_path(document: dict[str, Any]) -> str | None:
    file_url = document.get("fileUrl")
    if not file_url:
        return document.get("file_path")
    if not file_url.startswith("/uploads/"):
        return file_url
    return str((Path(UPLOAD_BASE_PATH) / file_url.replace("/uploads/", "", 1)).resolve())


def _slice_on_word_boundaries(text: str, width: int, step: int) -> list[str]:
    """Slice an unpunctuated span on word boundaries so terms are not cut mid-word."""
    if len(text) <= width:
        return [text]
    spans: list[str] = []
    start = 0
    while start < len(text):
        end = min(len(text), start + width)
        if end < len(text):
            ws = text.rfind(" ", start + DESC_CHUNK_MIN_CHARS, end)
            if ws > start:
                end = ws
        spans.append(text[start:end].strip())
        if end >= len(text):
            break
        nxt = start + step
        if nxt < end:
            ws_nxt = text.find(" ", nxt, end)
            if ws_nxt != -1:
                nxt = ws_nxt + 1
        start = max(nxt, start + 1)
    return spans


def _split_description_chunks(description: str, existing_names: set[str]) -> list[str]:
    """Split a control's extracted description into concise clauses not already covered by DPs."""
    if not description or not description.strip():
        return []
    raw_parts = re.split(
        r"\n+|(?<=[.;!?•✅])\s+|\s+(?=[A-Z][A-Za-z0-9 /&\-]{2,35}:\s)",
        description.strip(),
    )
    chunks: list[str] = []
    seen = set(existing_names)
    for part in raw_parts:
        clean = " ".join(part.split())
        if len(clean) < DESC_CHUNK_MIN_CHARS:
            continue
        for sub in _slice_on_word_boundaries(clean, DESC_WINDOW_CHARS, DESC_WINDOW_STEP):
            key = sub.lower()
            if len(sub) >= DESC_CHUNK_MIN_CHARS and key not in seen:
                seen.add(key)
                chunks.append(sub)
    return chunks


def _flatten_control_items(section: dict[str, Any], ctrl: dict[str, Any]) -> list[dict[str, Any]]:
    """Flatten both extracted deployment points and detailed control description clauses."""
    ctrl_id = ctrl.get("id")
    ctrl_name = ctrl.get("name")
    ctrl_desc = (ctrl.get("description") or "").strip()
    sec_id = section.get("id")
    sec_name = section.get("name")

    items: list[dict[str, Any]] = []
    existing_names: set[str] = set()
    for dp in ctrl.get("deployment_points") or []:
        if not isinstance(dp, dict):
            continue
        dp_name = (dp.get("name") or "").strip()
        if dp_name:
            existing_names.add(dp_name.lower())
        items.append(
            {
                "id": dp.get("id"),
                "name": dp.get("name"),
                "control_id": ctrl_id,
                "control_name": ctrl_name,
                "section_id": sec_id,
                "section_name": sec_name,
                "control_description": ctrl_desc,
            }
        )

    for idx, chunk in enumerate(_split_description_chunks(ctrl_desc, existing_names), start=1):
        items.append(
            {
                "id": f"DESC-{idx:02d}",
                "name": chunk,
                "control_id": ctrl_id,
                "control_name": ctrl_name,
                "section_id": sec_id,
                "section_name": sec_name,
                "control_description": ctrl_desc,
            }
        )
    return items


def _extracted_control_sections(ai: Any) -> list[Any]:
    if isinstance(ai, list):
        return ai
    if not isinstance(ai, dict):
        return []
    controls = ai.get("controls")
    nested_sections = controls.get("controls_data") if isinstance(controls, dict) else None
    return nested_sections or ai.get("controls_data") or []


def _flatten_section_controls(section: Any) -> list[dict[str, Any]]:
    if not isinstance(section, dict):
        return []
    return [
        item
        for control in section.get("controls") or []
        if isinstance(control, dict)
        for item in _flatten_control_items(section, control)
    ]


def flatten_extracted_dps(doc_ext) -> list[dict[str, Any]]:
    if not doc_ext or not doc_ext.aiExtraction:
        return []
    flattened: list[dict[str, Any]] = []
    for section in _extracted_control_sections(doc_ext.aiExtraction):
        flattened.extend(_flatten_section_controls(section))
    return flattened


async def _encode_extracted_texts(extracted: list[dict[str, Any]]) -> Any | None:
    if not extracted:
        return None
    try:
        model = get_embed_model()
        texts = [item.get("name", "") for item in extracted]
        if texts:
            embeddings = await asyncio.to_thread(model.encode, texts, convert_to_tensor=True)
            logger.info(
                "[COMPLIANCE-TASK] Pre-encoded %s extracted deployment points for fast semantic matching.",
                len(texts),
            )
            return embeddings
    except (OSError, RuntimeError, ValueError, TypeError):
        logger.exception("Failed to pre-encode extracted texts")
    return None


def _split_raw_chunks(raw_text: str) -> list[str]:
    """Split raw document text into meaningful chunks to prevent whole-file embedding dilution."""
    chunks = [line.strip() for line in raw_text.splitlines() if len(line.strip()) >= RAW_CHUNK_MIN_CHARS]
    if chunks:
        return chunks
    stripped = raw_text.strip()
    return [stripped[:1000]] if stripped else []


async def _encode_raw_text(raw_text: str) -> tuple[list[str], Any] | None:
    chunks = _split_raw_chunks(raw_text)
    if not chunks:
        return None
    try:
        model = get_embed_model()
        chunk_embeddings = await asyncio.to_thread(
            model.encode, chunks, convert_to_tensor=True, show_progress_bar=False
        )
        logger.info("[COMPLIANCE-TASK] Pre-encoded %d raw_text chunks for fallback matching.", len(chunks))
        return chunks, chunk_embeddings
    except (OSError, RuntimeError, ValueError, TypeError):
        logger.exception("Failed to pre-encode raw_text chunks")
    return None


def _build_doc_trace_meta(dd, resolved_path: str | None) -> dict[str, str | None]:
    """Extract source document filename, path, source, and ID for compliance evidence tracing."""
    doc_dict = dd.document if hasattr(dd, "document") and isinstance(dd.document, dict) else {}
    file_path = (
        doc_dict.get("fileUrl") or doc_dict.get("file_path") or resolved_path or doc_dict.get("fileSource")
    )
    file_name = doc_dict.get("originalFileName") or doc_dict.get("fileName")
    if not file_name and file_path:
        file_name = Path(str(file_path)).name
    doc_id = getattr(dd, "id", None) or doc_dict.get("fileId")
    file_source = doc_dict.get("fileSource")
    return {
        "document_id": str(doc_id) if doc_id else None,
        "file_name": str(file_name) if file_name else None,
        "file_path": str(file_path) if file_path else None,
        "file_source": str(file_source) if file_source else None,
    }


def _attach_doc_trace_meta(
    items: list[dict[str, Any]], doc_meta: dict[str, str | None]
) -> list[dict[str, Any]]:
    """Attach source document traceability metadata to every flattened extracted evidence item."""
    for item in items:
        item.update(doc_meta)
    return items


async def load_evidence_context(session, dd):
    doc_dict = dd.document if hasattr(dd, "document") and dd.document else {}
    file_id = doc_dict.get("fileId") if doc_dict else getattr(dd, "id", "N/A")
    file_hash = doc_dict.get("fileHash") if doc_dict else None
    if not file_hash:
        logger.error("[COMPLIANCE-TASK] No fileHash in DeploymentDocument document field.")
        return None
    doc_ext = (
        await session.execute(select(DocumentExtraction).where(DocumentExtraction.fileHash == file_hash))
    ).scalar_one_or_none()
    path = _file_path(dd.document)
    doc_meta = _build_doc_trace_meta(dd, path)
    extracted = _attach_doc_trace_meta(flatten_extracted_dps(doc_ext), doc_meta)
    if extracted:
        logger.info(
            "[COMPLIANCE-TASK] Loaded structured extraction from DB for fileHash=%s | total_extracted_dps=%s",
            file_hash,
            len(extracted),
        )
    else:
        logger.warning(
            "[COMPLIANCE-TASK] No structured DocumentExtraction found for fileHash=%s. Falling back to raw file text.",
            file_hash,
        )

    embeddings = await _encode_extracted_texts(extracted)
    raw_text = extract_text_from_file(path) if not extracted and path else ""
    if not extracted and path and not raw_text:
        logger.error("[COMPLIANCE-TASK] Extraction missing and raw file text extraction failed.")
        return None

    raw_text_embedding = await _encode_raw_text(raw_text)
    return file_hash, extracted, embeddings, path, raw_text, raw_text_embedding, file_id, doc_meta


def evaluation_settings() -> dict[str, Any]:
    settings = get_settings()
    base = getattr(settings, "compliance_api_base", None) or os.environ.get("COMPLIANCE_API_BASE")
    model = getattr(settings, "compliance_model_name", "qwen7b") or os.environ.get("COMPLIANCE_MODEL_NAME")
    return {
        "openai_key": None,
        "openai_base": base or None,
        "model_name": model,
        "score_threshold": getattr(settings, "compliance_score_threshold", 0.7),
        "sim_high": getattr(settings, "compliance_sim_high", 80.0),
        "sim_medium": getattr(settings, "compliance_sim_medium", 60.0),
        "sim_low": getattr(settings, "compliance_sim_low", 40.0),
        "sim_semantic_min": getattr(settings, "similarity_threshold_medium", 50.0),
        "score_high": getattr(settings, "compliance_score_high", 0.95),
        "score_medium": getattr(settings, "compliance_score_medium", 0.75),
        "score_low": getattr(settings, "compliance_score_low", 0.60),
        "score_very_low": getattr(settings, "compliance_score_very_low", 0.30),
    }


def _control_matches(item_control_id: str | None, target_control_id: str | None) -> bool:
    """Match control IDs including compound slashed headers (e.g. 'A.8.1.1 / A.8.1.2')."""
    target = (target_control_id or "").strip().lower()
    if not target:
        return False
    return any(part.strip().lower() == target for part in (item_control_id or "").split("/"))


async def _score_candidate_indices(
    dp_text: str,
    texts: list[str],
    embeddings: Any,
    options: CandidateScoringOptions | None = None,
) -> tuple[float, int]:
    """Compute hybrid Bi-Encoder + CrossEncoder best score and index across selected candidates."""
    options = options or CandidateScoringOptions()
    if embeddings is None or not texts:
        return 0.0, -1
    if options.target_embedding is None:
        model = get_embed_model()
        target_embedding = await asyncio.to_thread(
            model.encode, dp_text, convert_to_tensor=True, show_progress_bar=False
        )
    else:
        target_embedding = options.target_embedding
    scores = util.cos_sim(target_embedding, embeddings)[0]
    pool = options.indices if options.indices is not None else list(range(len(texts)))
    if not pool:
        return 0.0, -1
    candidates = sorted(
        ((round(float(scores[idx].item()) * PERCENTAGE_SCALE, 2), idx) for idx in pool),
        key=lambda item: item[0],
        reverse=True,
    )[:RERANK_TOP_K]
    return await rerank_candidates_pct(
        dp_text,
        candidates,
        texts,
        always_rerank=options.always_rerank,
    )


async def _score_raw_text(
    raw_text: str, dp_text: str, raw_text_embedding: Any, target_emb: Any = None
) -> tuple[float, str]:
    if isinstance(raw_text_embedding, tuple) and len(raw_text_embedding) == 2:
        chunks, chunk_embeddings = raw_text_embedding
        try:
            best_score, best_idx = await _score_candidate_indices(
                dp_text,
                chunks,
                chunk_embeddings,
                CandidateScoringOptions(target_embedding=target_emb, always_rerank=False),
            )
            if best_idx >= 0:
                return best_score, chunks[best_idx]
        except (OSError, RuntimeError, ValueError, TypeError, LookupError):
            logger.exception("[COMPLIANCE-TASK] Failed scoring pre-encoded raw-text chunks")

    elif raw_text_embedding is not None:
        try:
            model = get_embed_model()
            target = target_emb
            if target is None:
                target = await asyncio.to_thread(
                    model.encode, dp_text, convert_to_tensor=True, show_progress_bar=False
                )
            score = round(float(util.cos_sim(raw_text_embedding, target).item()) * PERCENTAGE_SCALE, 2)
            return score, raw_text[:LLM_SNIPPET_MAX_CHARS]
        except (OSError, RuntimeError, ValueError, TypeError, AttributeError):
            logger.exception("[COMPLIANCE-TASK] Failed scoring pre-encoded raw text")

    score = await compute_similarity_async(raw_text[:LLM_SNIPPET_MAX_CHARS], dp_text)
    return score, raw_text[:LLM_SNIPPET_MAX_CHARS]


def _fallback_ctx_meta(ctx: tuple[Any, ...]) -> dict[str, str | None]:
    """Return document metadata from an evidence context tuple safely."""
    if len(ctx) > 7 and isinstance(ctx[7], dict):
        return ctx[7]
    path = ctx[3] if len(ctx) > 3 else None
    file_id = ctx[6] if len(ctx) > 6 else None
    return {
        "document_id": str(file_id) if file_id else None,
        "file_name": Path(str(path)).name if path else None,
        "file_path": str(path) if path else None,
        "file_source": None,
    }


def _collect_bi_pools_for_context(ctx: tuple[Any, ...], pools: EvidenceCandidatePools) -> None:
    """Append top control-scoped and global Bi-Encoder candidates from one document context."""
    _, extracted, embeddings, _, raw_text, raw_text_embedding, *_ = ctx
    if not extracted or embeddings is None:
        if raw_text:
            pools.raw_documents.append((raw_text, raw_text_embedding, _fallback_ctx_meta(ctx)))
        return

    scores = util.cos_sim(pools.target_embedding, embeddings)[0]
    doc_global: list[tuple[float, dict[str, Any]]] = []
    for idx, item in enumerate(extracted):
        score_pct = round(float(scores[idx].item()) * PERCENTAGE_SCALE, 2)
        if _control_matches(item.get("control_id"), pools.control_id):
            pools.control_candidates.append((score_pct, item))
        doc_global.append((score_pct, item))
    doc_global.sort(key=lambda pair: pair[0], reverse=True)
    pools.global_candidates.extend(doc_global[:RERANK_TOP_K])


async def _rerank_pooled_items(
    dp_text: str,
    pool: list[tuple[float, dict[str, Any]]],
    always_rerank: bool,
) -> tuple[float, dict[str, Any] | None]:
    """Run one CrossEncoder pass across top pooled candidates from all documents."""
    if not pool:
        return 0.0, None
    top = sorted(pool, key=lambda pair: pair[0], reverse=True)[:RERANK_TOP_K]
    texts = [item.get("name", "") for _, item in top]
    candidates = [(sc, idx) for idx, (sc, _) in enumerate(top)]
    best_score, best_idx = await rerank_candidates_pct(
        dp_text, candidates, texts, always_rerank=always_rerank
    )
    if best_idx < 0:
        return 0.0, None
    return best_score, top[best_idx][1]


def _resolve_evidence_thresholds(request: EvidenceSearchRequest) -> tuple[float, float]:
    settings = get_settings()
    low_thr = request.similarity_low if request.similarity_low is not None else settings.compliance_sim_low
    semantic_thr = (
        request.semantic_similarity_min
        if request.semantic_similarity_min is not None
        else settings.similarity_threshold_medium
    )
    return low_thr, semantic_thr


async def _build_candidate_pools(request: EvidenceSearchRequest) -> EvidenceCandidatePools:
    target_embedding = request.target_embedding
    if target_embedding is None:
        target_embedding = await asyncio.to_thread(
            get_embed_model().encode,
            request.deployment_point,
            convert_to_tensor=True,
            show_progress_bar=False,
        )

    pools = EvidenceCandidatePools(
        control_id=request.control_id,
        target_embedding=target_embedding,
    )
    for context in request.contexts:
        _collect_bi_pools_for_context(context, pools)
    return pools


async def _best_control_candidate(
    request: EvidenceSearchRequest,
    pools: EvidenceCandidatePools,
    threshold: float,
) -> tuple[Any, float, Any, str] | None:
    ctrl_score, ctrl_item = await _rerank_pooled_items(
        request.deployment_point,
        pools.control_candidates,
        always_rerank=True,
    )
    if ctrl_item and ctrl_score >= threshold:
        kind = "exact" if ctrl_item.get("id") == request.deployment_point_id else "control"
        return ctrl_item.get("name"), ctrl_score, ctrl_item, kind
    return None


async def _best_semantic_candidate(
    request: EvidenceSearchRequest,
    pools: EvidenceCandidatePools,
    threshold: float,
) -> tuple[Any, float, Any, str] | None:
    sem_score, sem_item = await _rerank_pooled_items(
        request.deployment_point,
        pools.global_candidates,
        always_rerank=False,
    )
    if sem_item and sem_score >= threshold:
        return sem_item.get("name"), sem_score, sem_item, "semantic"
    return None


async def _best_raw_candidate(
    request: EvidenceSearchRequest,
    pools: EvidenceCandidatePools,
    threshold: float,
) -> tuple[Any, float, Any, str] | None:
    best_raw, best_snippet, best_raw_meta = 0.0, "", None
    for raw_text, raw_text_emb, raw_meta in pools.raw_documents:
        score, snippet = await _score_raw_text(
            raw_text,
            request.deployment_point,
            raw_text_emb,
            target_emb=pools.target_embedding,
        )
        if score > best_raw:
            best_raw, best_snippet, best_raw_meta = score, snippet, raw_meta
    if best_snippet and best_raw >= threshold:
        raw_item = {"id": "RAW-CHUNK", "name": best_snippet[:240], **(best_raw_meta or {})}
        return best_snippet, best_raw, raw_item, "raw_fallback"
    return None


async def collect_best_evidence(
    request: EvidenceSearchRequest,
) -> tuple[Any, float, Any, str]:
    low_thr, semantic_thr = _resolve_evidence_thresholds(request)
    pools = await _build_candidate_pools(request)
    match = await _best_control_candidate(request, pools, low_thr)
    if match:
        return match
    match = await _best_semantic_candidate(request, pools, semantic_thr)
    if match:
        return match
    match = await _best_raw_candidate(request, pools, low_thr)
    if match:
        return match
    return None, 0.0, None, "none"
