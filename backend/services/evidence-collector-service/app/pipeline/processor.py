import asyncio
import logging

from sqlalchemy.exc import SQLAlchemyError
from vora_shared.database import session_scope

from app.collectors.collector_manager import collect_files
from app.db.queries import (
    get_framework_merge,
    get_live_framework,
    is_processed,
    mark_processed,
    save_deployment_document,
)
from app.pipeline.helpers import extract_deployment_points
from app.services.ai_extractor import trigger_ai_extraction, trigger_evaluation
from app.services.downloader import download_file
from app.utils.live_logs import add_live_log


def save_file_to_uploads(path: str) -> str:
    return path


logger = logging.getLogger(__name__)


def run_pipeline(source: str = "local"):
    asyncio.run(_run_pipeline(source))


async def _run_pipeline(source: str):
    framework_data = await _load_live_framework_data()
    if not framework_data:
        return
    framework, merge_data = framework_data

    deployment_points = extract_deployment_points(merge_data["controls"])
    _log_pipeline_info(f"Deployment points found: {len(deployment_points)}")
    if not deployment_points:
        _log_pipeline_info("No deployment points with path and source found")
        return

    source_paths = _source_paths_for(deployment_points, source)
    _log_pipeline_info(f"Source paths: {source_paths}")
    if not source_paths:
        _log_pipeline_info(f"No paths found for source: {source}")
        return

    files = collect_files(source, {"paths": source_paths})
    _log_pipeline_info(f"Total files fetched: {len(files)}")
    if not files:
        _log_pipeline_info("No files collected")
        return

    async with session_scope() as db:
        for file_entry in files:
            await _process_pipeline_file(db, framework, file_entry)


def _log_pipeline_info(message: str) -> None:
    logger.info(message)
    add_live_log(message)


async def _load_live_framework_data() -> tuple[dict, dict] | None:
    async with session_scope() as db:
        framework = await get_live_framework(db)
        if not framework:
            _log_pipeline_info("No LIVE deployment framework found")
            return None

        merge_id = framework.get("merge_document")
        if not merge_id:
            _log_pipeline_info("LIVE package has no merge document")
            return None

        merge_data = await get_framework_merge(db, merge_id)
        if not merge_data:
            _log_pipeline_info(f"Merge document not found: {merge_id}")
            return None

    _log_pipeline_info(f"LIVE package found: {framework['package_version']}")
    return framework, merge_data


def _source_paths_for(deployment_points: list[dict], source: str) -> list[str]:
    return [point["path"] for point in deployment_points if point["source"].lower() == source.lower()]


async def _process_pipeline_file(db, framework: dict, file_entry: dict) -> None:
    path = file_entry.get("file_path")
    if not path:
        logger.warning("Skipping invalid file entry: %s", file_entry)
        return

    framework_id = framework["framework_id"]
    if await is_processed(db, path, framework_id):
        logger.info("Already processed: %s", path)
        return

    try:
        _log_pipeline_info(f"Processing: {path}")
        local_path = (
            download_file(path, file_entry.get("expected_bucket_owner")) if path.startswith("s3://") else path
        )
        saved_path = save_file_to_uploads(local_path)
        _log_pipeline_info(f"Saved file: {saved_path}")

        deployment_document, extraction_status = await save_deployment_document(
            db=db,
            framework=framework,
            file_path=saved_path,
            file_source=path,
            uploaded_by="system",
        )
        document_id = deployment_document.id
        _log_pipeline_info(f"Deployment document id: {document_id}")
        _trigger_document_processing(document_id, extraction_status)
        await mark_processed(db, path, framework_id)
    except (SQLAlchemyError, OSError, RuntimeError, ValueError, TypeError, LookupError) as error:
        logger.exception("Error processing %s", path)
        add_live_log(f"Error processing {path}: {error}")


def _trigger_document_processing(document_id: str, extraction_status: str) -> None:
    logger.debug("checking extraction status: %s", extraction_status)
    if extraction_status == "pending":
        response = trigger_ai_extraction(document_id)
        _log_pipeline_info(f"AI Extraction Response: {response}")
    elif extraction_status == "extracted":
        response = trigger_evaluation(document_id)
        _log_pipeline_info(f"AI Evaluation Response: {response}")
