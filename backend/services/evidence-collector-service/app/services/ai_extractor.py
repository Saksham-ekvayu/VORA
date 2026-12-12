import requests
from vora_shared.config import get_settings

settings = get_settings()


def trigger_ai_extraction(document_id: str):
    response = requests.post(
        f"{settings.gateway_url}/api/extract/deployment-document/{document_id}/ai-extract",
        headers={
            "accept": "application/json",
            "X-API-Key": settings.x_api_key,
        },
        timeout=120,
    )

    try:
        return response.json()
    except ValueError:
        return {
            "status_code": response.status_code,
            "text": response.text,
        }


def trigger_evaluation(document_id: str):
    response = requests.post(
        f"{settings.gateway_url}/api/compliance-agent/evaluate/{document_id}",
        headers={
            "accept": "application/json",
            "X-API-Key": settings.x_api_key,
        },
        timeout=120,
    )

    try:
        return response.json()
    except ValueError:
        return {
            "status_code": response.status_code,
            "text": response.text,
        }
