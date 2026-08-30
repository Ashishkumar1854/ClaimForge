from __future__ import annotations

import base64
import json
import time
from dataclasses import dataclass
from typing import Any, Dict
from urllib import error, request


@dataclass
class ServiceResult:
    http_status: int
    payload: Dict[str, Any]
    elapsed_seconds: float


def analyze_pdf_bytes(pdf_bytes: bytes, ai_service_url: str, timeout_seconds: int = 600) -> ServiceResult:
    """Call the current AI service directly, bypassing MongoDB and the Node backend."""

    payload = json.dumps(
        {
            "fileData": base64.b64encode(pdf_bytes).decode("ascii"),
            "callback_url": None,
        }
    ).encode("utf-8")

    endpoint = ai_service_url.rstrip("/") + "/analyze"
    req = request.Request(
        endpoint,
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    started = time.perf_counter()
    try:
        with request.urlopen(req, timeout=timeout_seconds) as response:
            raw = response.read().decode("utf-8")
            http_status = response.status
    except error.HTTPError as exc:
        raw = exc.read().decode("utf-8", errors="replace")
        http_status = exc.code
    elapsed = time.perf_counter() - started

    try:
        parsed = json.loads(raw) if raw else {}
    except json.JSONDecodeError:
        parsed = {"raw": raw}

    return ServiceResult(http_status=http_status, payload=parsed, elapsed_seconds=elapsed)
