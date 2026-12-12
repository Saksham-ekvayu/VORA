"""Async merge runners for deployment packages and frameworks."""

from __future__ import annotations

import asyncio
import logging
from typing import Any

import httpx
from openai import OpenAIError
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession
from vora_shared import messages as msg
from vora_shared.database import session_scope
from vora_shared.ids import new_id
from vora_shared.models import (
    DeploymentFramework,
    DeploymentPackageMerge,
    DocumentExtraction,
    Framework,
    FrameworkMerge,
    PackageComparison,
    find_merge_by_hashes,
)

from app.services.control_merger import merge_controls_cumulative
from app.services.extraction_runner import (
    iso_now,
    update_deployment_framework_merge_document_status,
)

logger = logging.getLogger(__name__)


async def _get_deployment_package(session: Any, df_id: str, pkg_ver: str) -> dict[str, Any] | None:
    deployment_framework = await session.get(DeploymentFramework, df_id)
    if not deployment_framework:
        logger.error("[PACKAGE-MERGE] Deployment Framework not found: %s", df_id)
        return None
    package = next(
        (
            item
            for item in (deployment_framework.packages or [])
            if isinstance(item, dict) and item.get("packageVersion") == pkg_ver
        ),
        None,
    )
    if not package:
        logger.error("[PACKAGE-MERGE] Package not found: %s", pkg_ver)
        return None
    logger.info("[PACKAGE-MERGE] Package found | version=%s", pkg_ver)
    return package


async def _get_document_sections(
    session: Any, document: dict[str, Any]
) -> tuple[list[dict[str, Any]], str | None]:
    file_id = document.get("fileId")
    file_hash = document.get("fileHash")
    ai_extraction = document.get("aiExtraction")
    if not ai_extraction:
        logger.info("[PACKAGE-MERGE] Skipping document - no extraction reference | fileId=%s", file_id)
        return [], None
    existing_id = None
    if isinstance(ai_extraction, str):
        existing_id = ai_extraction
    elif isinstance(ai_extraction, dict):
        existing_id = ai_extraction.get("id")
    doc_ext = await session.get(DocumentExtraction, existing_id) if existing_id else None
    ai_ext_data = doc_ext.aiExtraction if doc_ext else None
    status = ai_ext_data.get("status") if isinstance(ai_ext_data, dict) else None
    if status != "extracted":
        logger.info(
            "[PACKAGE-MERGE] Skipping document - not extracted | fileId=%s | status=%s", file_id, status
        )
        return [], None
    controls_block = ai_ext_data.get("controls", {}) if isinstance(ai_ext_data, dict) else {}
    controls_data: list[dict[str, Any]] = []
    if isinstance(controls_block, dict):
        controls_data = controls_block.get("controls_data", [])
    elif isinstance(controls_block, list):
        controls_data = controls_block
    if controls_data:
        logger.info("[PACKAGE-MERGE] Added document | fileId=%s | sections=%s", file_id, len(controls_data))
    return controls_data, file_hash


async def _collect_deployment_package_sections(
    session: Any, package: dict[str, Any]
) -> tuple[list[dict[str, Any]], list[str]]:
    sections: list[dict[str, Any]] = []
    file_hashes: list[str] = []
    for document in package.get("documents") or []:
        if not isinstance(document, dict):
            continue
        controls_data, file_hash = await _get_document_sections(session, document)
        sections.extend(controls_data)
        if file_hash:
            file_hashes.append(file_hash)
    return sections, sorted(set(file_hashes))


async def _get_or_create_deployment_merge(
    session: Any, package: dict[str, Any], file_hashes: list[str]
) -> DeploymentPackageMerge:
    merge_id = package.get("mergeDocument")
    existing_merge = await session.get(DeploymentPackageMerge, merge_id) if merge_id else None
    if not existing_merge and file_hashes:
        existing_merge = (
            (
                await session.execute(
                    select(DeploymentPackageMerge)
                    .where(DeploymentPackageMerge.fileHashes == file_hashes)
                    .order_by(DeploymentPackageMerge.createdAt.desc())
                )
            )
            .scalars()
            .first()
        )
    if not existing_merge:
        existing_merge = DeploymentPackageMerge(id=new_id(), fileHashes=file_hashes, status="processing")
    else:
        existing_merge.status = "processing"
        existing_merge.fileHashes = file_hashes
    session.add(existing_merge)
    await session.commit()
    return existing_merge


async def _mark_empty_deployment_merge(session: Any, merge: DeploymentPackageMerge) -> None:
    logger.warning("[PACKAGE-MERGE] No extracted sections found in package")
    merge.status = "failed"
    merge.summary = {"message": msg.DOCUMENT_EXTRACTION_MESSAGES["NO_EXTRACTED_SECTIONS"]}
    session.add(merge)
    await session.commit()


async def _save_deployment_package_merge(
    session: Any,
    merge: DeploymentPackageMerge,
    file_hashes: list[str],
    merged_controls: list[dict[str, Any]],
    merge_summary: dict[str, Any],
) -> dict[str, Any]:
    total_ctrls = sum(
        len(section.get("controls", [])) for section in merged_controls if isinstance(section, dict)
    )
    total_secs = len(merged_controls)
    total_dps = sum(
        sum(len(c.get("deployment_points", [])) for c in s.get("controls", []) if isinstance(s, dict))
        for s in merged_controls
        if isinstance(s, dict)
    )
    final_summary = dict(merge_summary) if isinstance(merge_summary, dict) else {}
    final_summary.pop("new_sections", None)
    final_summary.update(
        {
            "new_controls": final_summary.get("new_controls", total_ctrls),
            "new_dps": final_summary.get("new_dps", total_dps),
            "merged_controls": final_summary.get("merged_controls", 0),
            "total_controls": total_ctrls,
            "total_sections": total_secs,
            "total_dps": total_dps,
        }
    )
    final_summary.pop("new_sections", None)

    controls_payload = {
        "controls_data": merged_controls,
        "total_controls": total_ctrls,
        "total_sections": total_secs,
    }
    await _save_merge_to_framework_merge(session, file_hashes, merged_controls, merge_summary)
    merge.status = "merged"
    merge.fileHashes = file_hashes
    merge.controls = controls_payload
    merge.summary = final_summary
    session.add(merge)
    await session.flush()
    await session.commit()
    return controls_payload


async def _mark_deployment_merge_failed(df_id: str, pkg_ver: str, message: str) -> None:
    async with session_scope() as session:
        deployment_framework = await session.get(DeploymentFramework, df_id)
        if not deployment_framework:
            return
        package = next(
            (
                item
                for item in (deployment_framework.packages or [])
                if isinstance(item, dict) and item.get("packageVersion") == pkg_ver
            ),
            None,
        )
        merge_id = package.get("mergeDocument") if package else None
        if not merge_id:
            return
        merge = await session.get(DeploymentPackageMerge, merge_id)
        if not merge:
            return
        merge.status = "failed"
        merge.summary = {"message": message}
        session.add(merge)
        await session.commit()


async def run_deployment_package_merge(df_id: str, pkg_ver: str) -> None:
    """Merge all extracted documents in a deployment framework package."""
    df_id = str(df_id).strip()
    pkg_ver = str(pkg_ver).strip()
    logger.info("[PACKAGE-MERGE-START] Package Merge Started | df=%s | version=%s", df_id, pkg_ver)
    try:
        async with session_scope() as session:
            package = await _get_deployment_package(session, df_id, pkg_ver)
            if not package:
                return
            all_sections, file_hashes = await _collect_deployment_package_sections(session, package)
            merge = await _get_or_create_deployment_merge(session, package, file_hashes)
            await update_deployment_framework_merge_document_status(session, df_id, pkg_ver, merge.id)
            await session.commit()
            if not all_sections:
                await _mark_empty_deployment_merge(session, merge)
                return
            logger.info("[PACKAGE-MERGE] Merging documents...")
            merged_controls, merge_summary = await asyncio.to_thread(
                merge_controls_cumulative, [], all_sections
            )
            controls_payload = await _save_deployment_package_merge(
                session, merge, file_hashes, merged_controls, merge_summary
            )
            await _clear_deployment_framework_comparison_results(session, df_id)
            await session.commit()
            logger.info(
                "[PACKAGE-MERGE-SUCCESS] Complete | files=%s | controls=%s",
                len(file_hashes),
                controls_payload["total_controls"],
            )
    except (
        SQLAlchemyError,
        OpenAIError,
        httpx.HTTPError,
        OSError,
        RuntimeError,
        ValueError,
        TypeError,
        LookupError,
    ) as exc:
        logger.exception("[PACKAGE-MERGE-ERROR] Package merge failed")
        try:
            await _mark_deployment_merge_failed(df_id, pkg_ver, f"Merge failed: {exc!s}")
        except (SQLAlchemyError, OSError, RuntimeError, ValueError, TypeError):
            logger.exception("[PACKAGE-MERGE] Failed to update failure status")


async def _clear_deployment_framework_comparison_results(session: Any, df_id: str) -> None:
    """Clear/reset stale comparison results after merge so they get recalculated."""
    try:

        # Find all comparisons for this deployment framework package
        comparisons = (
            (
                await session.execute(
                    select(PackageComparison).where(PackageComparison.deploymentFrameworkId == df_id)
                )
            )
            .scalars()
            .all()
        )

        cleared_count = 0
        for pc in comparisons:
            if isinstance(pc.comparison, dict):
                # Reset the comparison_result to empty so it gets recalculated
                pc.comparison["comparison_result"] = []
                pc.comparison["comparison_score"] = 0
                pc.comparison["status"] = "pending_recalculation"
                session.add(pc)
                cleared_count += 1

        if cleared_count > 0:
            logger.info("[PACKAGE-MERGE] Cleared %s comparison records for recalculation", cleared_count)
        await session.flush()

    except (SQLAlchemyError, OSError, RuntimeError, ValueError, TypeError) as e:
        logger.warning("[PACKAGE-MERGE]  Could not clear comparisons (non-critical): %s", e)


async def _save_merge_to_framework_merge(
    session: Any,
    file_hashes: list[str],
    merged_controls: list[dict[str, Any]],
    merge_summary: dict[str, Any],
) -> None:
    """Save merged controls to framework_merges table (canonical storage by mergeHashes)."""
    sorted_hashes = sorted(file_hashes)

    existing = (
        (await session.execute(select(FrameworkMerge).where(FrameworkMerge.mergeHashes == sorted_hashes)))
        .scalars()
        .first()
    )

    total_ctrls = sum(len(s.get("controls", [])) for s in merged_controls if isinstance(s, dict))
    total_secs = len(merged_controls)
    total_dps = sum(
        sum(len(c.get("deployment_points", [])) for c in s.get("controls", []) if isinstance(c, dict))
        for s in merged_controls
        if isinstance(s, dict)
    )

    final_summary = dict(merge_summary) if isinstance(merge_summary, dict) else {}
    final_summary.pop("new_sections", None)
    final_summary.update(
        {
            "new_controls": final_summary.get("new_controls", total_ctrls),
            "new_dps": final_summary.get("new_dps", total_dps),
            "merged_controls": final_summary.get("merged_controls", 0),
            "total_controls": total_ctrls,
            "total_sections": total_secs,
            "total_dps": total_dps,
        }
    )
    final_summary.pop("new_sections", None)

    controls_payload = {
        "status": "merged",
        "message": msg.DOCUMENT_EXTRACTION_MESSAGES["FRAMEWORK_AI_EXTRACTION_COMPLETED"],
        "timestamp": iso_now(),
        "controls_data": merged_controls,
        "total_controls": total_ctrls,
        "total_sections": total_secs,
    }

    if existing:
        logger.info("[MERGE-TABLE] Updating existing merge...")
        existing.controls = controls_payload
        existing.summary = final_summary
        existing.mergeHashes = sorted_hashes
        session.add(existing)
    else:
        merge_record = FrameworkMerge(
            id=new_id(),
            mergeHashes=sorted_hashes,
            controls=controls_payload,
            summary=final_summary,
        )
        session.add(merge_record)
        logger.info(
            "[MERGE-TABLE] Saved merge | hashes=%s | controls=%s",
            len(sorted_hashes),
            controls_payload["total_controls"],
        )


# Framework user-triggered merge
# ---------------------------------------------------------------------------


def _framework_document_hashes(framework: Framework) -> list[str]:
    documents = [
        doc if isinstance(doc, dict) else doc.model_dump(mode="json") for doc in (framework.documents or [])
    ]
    return [str(doc["fileHash"]) for doc in documents if doc.get("fileHash")]


async def _load_controls_by_hash(session: AsyncSession, file_hashes: list[str]):
    controls_by_hash: dict[str, Any] = {}
    for file_hash in file_hashes:
        extraction = (
            await session.execute(select(DocumentExtraction).where(DocumentExtraction.fileHash == file_hash))
        ).scalar_one_or_none()
        if not extraction:
            message = msg.format_message(
                msg.DOCUMENT_EXTRACTION_MESSAGES["NO_EXTRACTION_FOR_HASH"], hash=file_hash
            )
            return None, message
        controls = (extraction.aiExtraction or {}).get("controls") or {}
        controls_by_hash[file_hash] = controls.get("controls_data", [])
    return controls_by_hash, None


async def _merge_document_controls(file_hashes: list[str], controls_by_hash: dict[str, list]):
    merged = list(controls_by_hash[file_hashes[0]])
    summary: dict[str, Any] = {}
    for file_hash in file_hashes[1:]:
        next_sections = controls_by_hash[file_hash]
        if next_sections:
            merged, summary = await asyncio.to_thread(merge_controls_cumulative, merged, next_sections)
    return merged, _summarize_merge(merged, summary or {})


def _summarize_merge(sections: list[dict[str, Any]], summary: dict[str, Any]) -> dict[str, Any]:
    total_controls = sum(len(section.get("controls", [])) for section in sections)
    total_points = sum(
        len(control.get("deployment_points", []))
        for section in sections
        for control in section.get("controls", [])
    )
    result = dict(summary)
    result.update(
        {
            "new_controls": result.get("new_controls", total_controls),
            "new_dps": result.get("new_dps", total_points),
            "merged_controls": result.get("merged_controls", 0),
            "total_controls": total_controls,
            "total_sections": len(sections),
            "total_dps": total_points,
        }
    )
    result.pop("new_sections", None)
    return result


async def _store_framework_merge(
    session: AsyncSession, merge: FrameworkMerge, sections: list[dict[str, Any]], summary: dict[str, Any]
):
    completed_at = iso_now()
    merge.controls = {
        "status": "merged",
        "message": msg.DOCUMENT_EXTRACTION_MESSAGES["MERGE_COMPLETED"],
        "timestamp": completed_at,
        "controls_data": sections,
        "total_controls": summary["total_controls"],
        "total_sections": summary["total_sections"],
    }
    merge.summary = summary
    session.add(merge)
    await session.commit()
    return completed_at


async def run_framework_merge(framework_id: str) -> dict[str, Any]:
    framework_id = str(framework_id).strip()
    async with session_scope() as session:
        framework = await session.get(Framework, framework_id)
        if not framework:
            message = msg.format_message(
                msg.FRAMEWORK_FILE_MESSAGES["FRAMEWORK_NOT_FOUND_ID"], id=framework_id
            )
            return {"success": False, "message": message, "data": None}
        file_hashes = _framework_document_hashes(framework)
        if not file_hashes:
            return {"success": False, "message": "Framework has no active documents to merge.", "data": None}
        sorted_hashes = sorted(set(file_hashes))

        existing_merge = await find_merge_by_hashes(session, sorted_hashes)
        if existing_merge:
            logger.info(
                "[MERGE-REUSE] Reusing existing merge %s for framework %s", existing_merge.id, framework_id
            )
            summary = existing_merge.summary or {}
            controls = existing_merge.controls or {}
            completed_at = controls.get("timestamp") or iso_now()
            return {
                "success": True,
                "message": msg.DOCUMENT_EXTRACTION_MESSAGES["MERGE_COMPLETED_SUCCESSFULLY"],
                "data": {
                    "framework_id": framework_id,
                    "merge_id": str(existing_merge.id),
                    "merged_controls": summary.get("total_controls", len(controls.get("controls_data", []))),
                    "total_sections": summary.get("total_sections", 0),
                    "total_dps": summary.get("total_dps", 0),
                    "summary": summary,
                    "completed_at": completed_at,
                },
            }

        controls_by_hash, load_error = await _load_controls_by_hash(session, sorted_hashes)
        if load_error:
            return {"success": False, "message": load_error, "data": None}
        merge = FrameworkMerge(mergeHashes=sorted_hashes, controls={}, summary={})
        session.add(merge)
        await session.flush()
        sections, summary = await _merge_document_controls(sorted_hashes, controls_by_hash)
        completed_at = await _store_framework_merge(session, merge, sections, summary)
        return {
            "success": True,
            "message": msg.DOCUMENT_EXTRACTION_MESSAGES["MERGE_COMPLETED_SUCCESSFULLY"],
            "data": {
                "framework_id": framework_id,
                "merge_id": str(merge.id),
                "merged_controls": summary["total_controls"],
                "total_sections": summary["total_sections"],
                "total_dps": summary["total_dps"],
                "summary": summary,
                "completed_at": completed_at,
            },
        }
