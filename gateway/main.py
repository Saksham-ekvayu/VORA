"""Local API Gateway for VORA Development.

This module provides an HTTP and WebSocket proxy to route incoming requests
from the frontend to the various backend microservices running locally.
"""

import asyncio
import logging
import os
import sys

import httpx
import websockets
from dotenv import load_dotenv
from fastapi import FastAPI, Request, Response, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

# Load variables from .env
load_dotenv()

SERVICE_NAME = os.getenv("SERVICE_NAME", "gateway")
PORT = int(os.getenv("PORT", "8000"))

# Create logs directory if it doesn't exist
os.makedirs("logs", exist_ok=True)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler("logs/gateway.log", mode="a"),
    ],
)
logger = logging.getLogger(SERVICE_NAME)

app = FastAPI(
    title=f"{SERVICE_NAME}",
    description="API Gateway for development to proxy requests to backend services",
)

# Allow CORS for local frontend testing
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def service_url(env_name: str, port: int) -> str:
    """Base URL of a backend service; override with e.g. AUTH_SERVICE_URL in Docker."""
    return os.getenv(env_name, f"http://localhost:{port}").rstrip("/")


AUTH = service_url("AUTH_SERVICE_URL", 7001)
PROFILE = service_url("PROFILE_SERVICE_URL", 7002)
DASHBOARD = service_url("DASHBOARD_SERVICE_URL", 7003)
FRAMEWORK_CATEGORY = service_url("FRAMEWORK_CATEGORY_SERVICE_URL", 7004)
FRAMEWORK = service_url("FRAMEWORK_SERVICE_URL", 7005)
DEPLOYMENT_FRAMEWORK = service_url("DEPLOYMENT_FRAMEWORK_SERVICE_URL", 7006)
EXTRACT_CONTROLS = service_url("EXTRACT_CONTROLS_SERVICE_URL", 7007)
COMPLIANCE_AGENT = service_url("COMPLIANCE_AGENT_SERVICE_URL", 7008)
AI_ANALYSIS = service_url("AI_ANALYSIS_SERVICE_URL", 7009)
EVIDENCE_COLLECTOR = service_url("EVIDENCE_COLLECTOR_SERVICE_URL", 7010)
NOTIFICATION = service_url("NOTIFICATION_SERVICE_URL", 7011)

ROUTES = {
    # authentication-service (7001)
    "/api/auth": f"{AUTH}/auth",
    # profile-service (7002)
    "/api/user": f"{PROFILE}/user",
    "/api/admin": f"{PROFILE}/admin",
    "/uploads": f"{PROFILE}/uploads",
    # dashboard-service (7003)
    "/api/dashboard/superadmin": f"{DASHBOARD}/dashboard/superadmin",
    "/api/dashboard/global-expert": f"{DASHBOARD}/dashboard/global-expert",
    "/api/dashboard/org-expert": f"{DASHBOARD}/dashboard/org-expert",
    "/api/dashboard/org-admin": f"{DASHBOARD}/dashboard/org-admin",
    "/api/dashboard/org-auditor": f"{DASHBOARD}/dashboard/org-auditor",
    # framework-category-service (7004)
    "/api/framework-categories": f"{FRAMEWORK_CATEGORY}/framework-categories",
    "/api/framework-category-service/framework-category-access": f"{FRAMEWORK_CATEGORY}/framework-category-access",
    # framework-service (7005)
    "/api/framework": f"{FRAMEWORK}/framework",
    "/api/assignment-frameworks": f"{FRAMEWORK}/assignment-frameworks",
    # deployment-framework-service (7006)
    "/api/deployment-frameworks": f"{DEPLOYMENT_FRAMEWORK}/deployment-frameworks",
    "/api/deployment-documents": f"{DEPLOYMENT_FRAMEWORK}/deployment-documents",
    # extract-controls-service (7007)
    "/api/extract": f"{EXTRACT_CONTROLS}/api/extract",
    # compliance-agent-service (7008)
    "/api/compliance-agent": f"{COMPLIANCE_AGENT}/api/compliance-agent",
    # ai-analysis-service (7009)
    "/api/comparison": f"{AI_ANALYSIS}/api/comparison",
    "/api/deployment-gap": f"{AI_ANALYSIS}/api/deployment-gap",
    "/api/config": f"{AI_ANALYSIS}/api/config",
    # evidence-collector (7010)
    "/api/evidence-collector": f"{EVIDENCE_COLLECTOR}/api/evidence-collector",
    # notification-service (7011)
    "/api/notifications": f"{NOTIFICATION}/notifications",
    "/api/inbox": f"{NOTIFICATION}/inbox",
    "/api/framework-tracking": f"{NOTIFICATION}/framework-tracking",
}

# Sort by length descending to match most specific prefix first
SORTED_ROUTES = sorted(ROUTES.items(), key=lambda x: len(x[0]), reverse=True)

client = httpx.AsyncClient(timeout=30.0)


def rewrite_location(location: str, prefix: str, target_base: str) -> str:
    """Map an upstream redirect (e.g. FastAPI's trailing-slash 307 to
    http://<service-host>/deployment-frameworks/) back to the gateway path,
    so browsers never see internal service host names."""
    if location.startswith(target_base):
        return prefix + location[len(target_base) :]
    return location


async def proxy_request(
    request: Request, target_url: str, prefix: str, target_base: str
):
    """Proxy an HTTP request to the target backend service."""
    method = request.method
    headers = dict(request.headers)
    headers.pop("host", None)
    content = await request.body()

    req = client.build_request(method, target_url, headers=headers, content=content)

    try:
        httpx_response = await client.send(req)
        excluded_headers = {
            "content-encoding",
            "content-length",
            "transfer-encoding",
            "connection",
        }
        response_headers = {
            k: v
            for k, v in httpx_response.headers.items()
            if k.lower() not in excluded_headers
        }
        if "location" in httpx_response.headers:
            response_headers = {
                k: v for k, v in response_headers.items() if k.lower() != "location"
            }
            response_headers["location"] = rewrite_location(
                httpx_response.headers["location"], prefix, target_base
            )

        return Response(
            content=httpx_response.content,
            status_code=httpx_response.status_code,
            headers=response_headers,
        )
    except httpx.RequestError:
        logger.exception("Error proxying request to %s", target_url)
        return Response(content="Gateway Timeout", status_code=504)


@app.api_route(
    "/{path:path}", methods=["GET", "POST", "PUT", "DELETE", "PATCH", "OPTIONS", "HEAD"]
)
async def gateway(path: str, request: Request):
    """Route HTTP requests to the appropriate backend service."""
    if path in ("", "/"):
        logger.info("[GATEWAY] Health check - root endpoint")
        return {
            "success": True,
            "message": "Welcome to the Local API Gateway. Use /api/... to reach backend services.",
        }
    if path in ("health", "/health"):
        logger.info("[GATEWAY] Health check endpoint")
        return {"success": True, "service": "gateway", "status": "healthy"}

    request_path = "/" + path if not path.startswith("/") else path
    logger.info(
        "[GATEWAY] Incoming request | method=%s | path=%s", request.method, request_path
    )

    matched_prefix = None
    target_base = None

    for prefix, target in SORTED_ROUTES:
        if request_path.startswith(prefix) and (
            len(request_path) == len(prefix) or request_path[len(prefix)] == "/"
        ):
            matched_prefix = prefix
            target_base = target
            break

    if matched_prefix is None or target_base is None:
        logger.warning("[GATEWAY] Service not found for path: %s", request_path)
        return Response(content="Service Not Found", status_code=404)

    remaining_path = request_path[len(matched_prefix) :]
    target_url = target_base + remaining_path

    if request.url.query:
        target_url += f"?{request.url.query}"

    logger.info("[GATEWAY] Routing to service | target=%s", target_url)
    return await proxy_request(request, target_url, matched_prefix, target_base)


@app.websocket("/{path:path}")
async def websocket_gateway(websocket: WebSocket, path: str):
    """Route WebSocket requests to the appropriate backend service."""
    request_path = "/" + path if not path.startswith("/") else path
    logger.info("[GATEWAY] Incoming WS request | path=%s", request_path)

    matched_prefix = None
    target_base = None

    for prefix, target in SORTED_ROUTES:
        if request_path.startswith(prefix) and (
            len(request_path) == len(prefix) or request_path[len(prefix)] == "/"
        ):
            matched_prefix = prefix
            target_base = target
            break

    if matched_prefix is None or target_base is None:
        logger.warning("[GATEWAY] WS Service not found for path: %s", request_path)
        await websocket.close(code=1008)
        return

    remaining_path = request_path[len(matched_prefix) :]
    # Convert http:// to ws://
    ws_target_base = target_base.replace("http://", "ws://").replace(
        "https://", "wss://"
    )
    target_url = ws_target_base + remaining_path

    query = websocket.scope.get("query_string", b"").decode("utf-8")
    if query:
        target_url += f"?{query}"

    logger.info("[GATEWAY] Routing WS to service | prefix=%s", matched_prefix)
    await websocket.accept()

    try:
        async with websockets.connect(target_url) as backend_ws:

            async def forward_to_backend():
                try:
                    while True:
                        data = await websocket.receive_text()
                        await backend_ws.send(data)
                except WebSocketDisconnect:
                    pass
                except (websockets.exceptions.WebSocketException, RuntimeError):
                    logger.exception("[GATEWAY] Error forwarding to backend")

            async def forward_to_client():
                try:
                    while True:
                        data = await backend_ws.recv()
                        await websocket.send_text(data)
                except websockets.exceptions.ConnectionClosed:
                    pass
                except (WebSocketDisconnect, RuntimeError):
                    logger.exception("[GATEWAY] Error forwarding to client")

            await asyncio.gather(
                forward_to_backend(),
                forward_to_client(),
            )
    except (websockets.exceptions.WebSocketException, OSError, RuntimeError):
        logger.exception("[GATEWAY] WS proxy error")
    finally:
        try:
            await websocket.close()
        except RuntimeError as e:
            logger.debug("[GATEWAY] WS already closed: %s", e)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("main:app", host="localhost", port=PORT, reload=True)
