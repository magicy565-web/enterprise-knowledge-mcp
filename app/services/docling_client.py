from __future__ import annotations

from typing import Any

import httpx

from app.core.config import settings


class DoclingConversionError(RuntimeError):
    """A non-retryable document or response error from Docling Serve."""


class DoclingClient:
    """Client for Docling Serve's synchronous file endpoint.

    The public ingestion API is asynchronous because Celery owns the job lifecycle.
    Docling Serve's file endpoint is synchronous: POST /v1/convert/file.
    """

    def __init__(self) -> None:
        self.base_url = settings.docling_serve_url.rstrip("/")
        self.headers = (
            {"X-Api-Key": settings.docling_serve_api_key}
            if settings.docling_serve_api_key
            else {}
        )

    def convert_file(self, filename: str, content: bytes, content_type: str) -> dict[str, Any]:
        timeout = httpx.Timeout(
            settings.docling_request_timeout_seconds,
            connect=15.0,
        )
        with httpx.Client(timeout=timeout, headers=self.headers) as client:
            files = [("files", (filename, content, content_type))]
            data = {
                "target_type": "inbody",
                "to_formats": ["md", "json"],
                "image_export_mode": "placeholder",
                "do_ocr": "true",
                "do_table_structure": "true",
                "table_mode": "accurate",
                "abort_on_error": "true",
            }
            response = client.post(
                f"{self.base_url}/v1/convert/file",
                files=files,
                data=data,
            )
            try:
                response.raise_for_status()
            except httpx.HTTPStatusError as exc:
                status_code = exc.response.status_code
                if 400 <= status_code < 500 and status_code not in {408, 429}:
                    detail = exc.response.text[:500]
                    raise DoclingConversionError(
                        f"Docling rejected the document (HTTP {status_code}): {detail}"
                    ) from exc
                raise

            try:
                payload = response.json()
            except ValueError as exc:
                raise DoclingConversionError(
                    "Docling Serve did not return JSON; ensure target_type=inbody is allowed"
                ) from exc

            document = payload.get("document") if isinstance(payload, dict) else None
            if isinstance(payload, dict) and payload.get("status") in {"failure", "skipped"}:
                raise DoclingConversionError("Docling did not successfully convert this source")
            if not isinstance(document, dict):
                detail = payload.get("failure") if isinstance(payload, dict) else None
                raise DoclingConversionError(
                    f"Docling result did not contain a document object: {detail or 'unknown error'}"
                )
            if not document.get("md_content") and not document.get("json_content"):
                raise DoclingConversionError(
                    "Docling returned no Markdown or structured JSON content"
                )
            return payload
