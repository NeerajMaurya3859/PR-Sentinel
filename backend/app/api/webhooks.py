import json
import logging

from fastapi import APIRouter, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse
from pydantic import ValidationError

from app.api.errors import ApiError
from app.config import get_settings
from app.db.session import new_session
from app.github.events import HANDLED_ACTIONS, PullRequestEvent
from app.github.ingest import ingest
from app.github.signature import verify_signature

router = APIRouter()
log = logging.getLogger(__name__)


async def _read_limited(request: Request, limit: int) -> bytes:
    body = bytearray()
    async for chunk in request.stream():
        body.extend(chunk)
        if len(body) > limit:
            raise ApiError(413, "payload_too_large", "Webhook body is too large")
    return bytes(body)


def _ingest(delivery_id: str, event: PullRequestEvent) -> tuple[str, int]:
    with new_session() as session:
        return ingest(session, delivery_id, event, get_settings().analysis_version)


@router.post("/webhooks/github", summary="Receive GitHub App webhooks")
async def github_webhook(request: Request):
    settings = get_settings()
    body = await _read_limited(request, settings.max_webhook_bytes)

    # Verify before parsing: unauthenticated input never reaches the JSON parser.
    if not verify_signature(settings.github_webhook_secret.get_secret_value(), body,
                            request.headers.get("x-hub-signature-256")):
        raise ApiError(401, "invalid_signature", "Signature check failed")

    name = request.headers.get("x-github-event", "")
    if name == "ping":
        return {"status": "pong"}
    if name != "pull_request":
        return JSONResponse({"status": "ignored"}, status_code=202)

    delivery_id = request.headers.get("x-github-delivery", "")
    if not 0 < len(delivery_id) <= 64:
        raise ApiError(400, "invalid_delivery", "Missing or invalid delivery id")

    try:
        payload = json.loads(body)
        if not isinstance(payload, dict):
            raise ValueError("not an object")
        if payload.get("action") not in HANDLED_ACTIONS:
            return JSONResponse({"status": "ignored"}, status_code=202)
        event = PullRequestEvent.model_validate(payload)
    except (ValueError, ValidationError):
        raise ApiError(400, "invalid_payload", "Payload is not a valid pull_request event")

    try:
        status, run_id = await run_in_threadpool(_ingest, delivery_id, event)
    except Exception:
        log.exception("could not ingest delivery")
        raise ApiError(503, "unavailable", "Could not queue the analysis")

    log.info("delivery=%s run=%s status=%s", delivery_id, run_id, status)
    return JSONResponse({"status": status, "run_id": run_id}, status_code=202)
