from __future__ import annotations

import time
from typing import Any

import httpx

from app.core.config import settings


class DoclingConversionError(RuntimeError):
    pass


class DoclingClient:
    def __init__(self) -> None:
        self.base_url = settings.docling_serve_url.rstrip("/")
        self.headers = {"X-Api-Key": settings.docling_serve_api_key} if settings.docling_serve_api_key else {}

    def convert_file(self, filename: str, content: bytes, content_type: str) -> dict[str, Any]:
        timeout = httpx.Timeout(settings.docling_request_timeout_seconds)
        with httpx.Client(timeout=timeout, headers=self.headers) as client:
            files = {"files": (filename, content, content_type)}
            data = [
                ("to_formats", "md"),
                ("to_formats", "json"),
                ("image_export_mode", "placeholder"),
                ("do_ocr", "true"),
                ("do_table_structure", "true"),
                ("table_mode", "accurate"),
                ("abort_on_error", "true"),
            ]
            response = client.post(
                f"{self.base_url}/v1/convert/file/async",
                files=files,
                data=data,
            )
            response.raise_for_status()
            task = response.json()
            task_id = task.get("task_id")
            if not task_id:
                raise DoclingConversionError("Docling Serve did not return a task_id")

            deadline = time.monotonic() + settings.docling_poll_timeout_seconds
            task_status = str(task.get("task_status", "pending")).lower()
            while task_status in {"pending", "started"}:
                if time.monotonic() >= deadline:
                    raise TimeoutError(f"Docling task {task_id} timed out")
                time.sleep(settings.docling_poll_interval_seconds)
                poll = client.get(f"{self.base_url}/v1/status/poll/{task_id}")
                poll.raise_for_status()
                task = poll.json()
                task_status = str(task.get("task_status", "")).lower()

            if task_status != "success":
                detail = task.get("error_message") or task.get("failure") or "unknown conversion failure"
                raise DoclingConversionError(f"Docling conversion failed: {detail}")

            result = client.get(f"{self.base_url}/v1/result/{task_id}")
            result.raise_for_status()
            payload = result.json()
            document = payload.get("document")
            if not isinstance(document, dict):
                raise DoclingConversionError("Docling result did not contain a document object")
            if not document.get("md_content") and not document.get("json_content"):
                raise DoclingConversionError("Docling returned no Markdown or structured JSON content")
            return payload
