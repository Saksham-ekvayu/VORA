"""Pipeline report and collected-file routes."""

import os
from pathlib import Path

from fastapi import APIRouter, Query, WebSocket
from fastapi.responses import FileResponse
from vora_shared import messages as msg
from vora_shared.websockets import authenticate_ws, handle_polling_websocket

from app.utils.live_logs import live_logs

router = APIRouter(tags=["Evidence Collector APIs"])


@router.get("/generate-report")
def generate_report():
    log_file = "logs/pipeline.log"

    if not os.path.exists(log_file):
        return {"status": False, "message": msg.EVIDENCE_COLLECTOR_MESSAGES["NO_LOGS_FOUND"]}

    with open(log_file, "r", encoding="utf-8") as file:
        content = file.read()

    report_path = "reports/pipeline_report.txt"
    os.makedirs("reports", exist_ok=True)

    with open(report_path, "w", encoding="utf-8") as report:
        report.write(content)

    return {
        "status": True,
        "message": msg.EVIDENCE_COLLECTOR_MESSAGES["REPORT_GENERATED"],
        "report_path": report_path,
    }


@router.get("/download-report")
def download_report():
    report_path = "reports/pipeline_report.txt"
    if not os.path.exists(report_path):
        return {"status": False, "message": msg.EVIDENCE_COLLECTOR_MESSAGES["REPORT_NOT_FOUND"]}

    return FileResponse(
        path=report_path,
        filename="pipeline_report.txt",
        media_type="application/octet-stream",
    )


@router.get("/list-downloaded-files")
def list_downloaded_files():
    folder = "aws_files"
    if not os.path.exists(folder):
        return {"status": False, "message": msg.EVIDENCE_COLLECTOR_MESSAGES["NO_FILES_FOUND"]}

    files = []
    for file in os.listdir(folder):
        file_path = os.path.join(folder, file)
        files.append({"file_name": file, "file_path": file_path, "size": os.path.getsize(file_path)})

    return {"status": True, "total_files": len(files), "files": files}


@router.get("/download-file")
def download_file_api(file_name: str):
    safe_name = Path(file_name).name
    if not safe_name or safe_name != file_name or safe_name in {".", ".."}:
        return {"status": False, "message": msg.EVIDENCE_COLLECTOR_MESSAGES["FILE_NOT_FOUND"]}

    base_dir = Path("aws_files").resolve()
    file_path = (base_dir / safe_name).resolve()
    if not file_path.is_relative_to(base_dir) or not file_path.is_file():
        return {"status": False, "message": msg.EVIDENCE_COLLECTOR_MESSAGES["FILE_NOT_FOUND"]}

    return FileResponse(path=str(file_path), filename=safe_name, media_type="application/octet-stream")


@router.websocket("/live-logs")
async def get_live_logs_ws(
    websocket: WebSocket,
    token: str | None = Query(None),
    tenant_id: str | None = Query(None, alias="tenantId"),
):
    ctx = await authenticate_ws(websocket, token, tenant_id)
    if not ctx:
        return

    def poll_logs():
        return {"status": True, "total_logs": len(live_logs), "logs": live_logs}

    await handle_polling_websocket(websocket, poll_func=poll_logs, poll_interval=5)
