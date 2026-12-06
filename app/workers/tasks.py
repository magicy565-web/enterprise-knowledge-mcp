from __future__ import annotations

import json
import logging
from pathlib import Path
from uuid import UUID, uuid4

from celery import Task
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.knowledge.ledger import Ledger
from app.models.source import ParseArtifact, Source
from app.services.clamav import MalwareDetectedError, scan_bytes
from app.services.docling_client import DoclingClient, DoclingConversionError
from app.services.storage import get_storage
from app.workers.celery_app import celery_app

logger = logging.getLogger(__name__)
sync_engine = create_engine(settings.sync_database_url, pool_pre_ping=True)


@celery_app.task(
    bind=True,
    name="app.workers.tasks.process_source",
    max_retries=3,
    default_retry_delay=30,
)
def process_source(self: Task, source_id: str, tenant_id: str) -> dict[str, str]:
    source_uuid = UUID(source_id)
    tenant_uuid = UUID(tenant_id)

    with Session(sync_engine) as session:
        source = session.scalar(
            select(Source).where(
                Source.id == source_uuid,
                Source.tenant_id == tenant_uuid,
            )
        )
        if source is None:
            return {"source_id": source_id, "status": "not_found"}
        source.processing_status = "processing"
        source.processing_attempts += 1
        source.last_error = None
        session.commit()
        filename = source.filename
        content_type = source.content_type
        storage_key = source.storage_key
        company_id = source.company_id

    try:
        storage = get_storage()
        original = storage.get_bytes(storage_key)
        scan_result = scan_bytes(original)
        if Path(filename).suffix.lower() in {".md", ".txt"}:
            try:
                text = original.decode("utf-8-sig")
            except UnicodeDecodeError:
                payload = DoclingClient().convert_file(filename, original, content_type)
                parser_name = "docling"
            else:
                parser_name = "utf8"
                payload = {"document": {"md_content": text, "json_content": {"version": "1"}},
                           "status": "success"}
        else:
            parser_name = "docling"
            payload = DoclingClient().convert_file(filename, original, content_type)
        document = payload["document"]
        markdown = document.get("md_content") or ""
        document_json = document.get("json_content") or {}
        if not isinstance(document_json, dict):
            document_json = {"document": document_json}

        artifact_id = uuid4()
        base_key = (
            f"tenants/{tenant_uuid}/companies/{company_id}/sources/{source_uuid}/"
            f"artifacts/{artifact_id}"
        )
        markdown_key = f"{base_key}/document.md"
        json_key = f"{base_key}/document.json"
        storage.put_bytes(markdown_key, markdown.encode("utf-8"), "text/markdown; charset=utf-8")
        storage.put_bytes(
            json_key,
            json.dumps(document_json, ensure_ascii=False, default=str).encode("utf-8"),
            "application/json",
        )

        pages = document_json.get("pages")
        page_count = len(pages) if isinstance(pages, (dict, list)) else None
        metadata = {
            "docling_status": payload.get("status"),
            "docling_processing_time": payload.get("processing_time"),
            "docling_errors": payload.get("errors", []),
            "docling_timings": payload.get("timings", {}),
            "malware_scan": scan_result,
            "source_filename": filename,
        }
        processing_time = payload.get("processing_time")
        processing_time_ms = (
            int(float(processing_time) * 1000)
            if isinstance(processing_time, (int, float))
            else None
        )

        with Session(sync_engine) as session:
            current = session.scalar(
                select(Source).where(
                    Source.id == source_uuid,
                    Source.tenant_id == tenant_uuid,
                )
            )
            if current is None:
                return {"source_id": source_id, "status": "not_found"}
            artifact = ParseArtifact(
                id=artifact_id,
                tenant_id=tenant_uuid,
                source_id=source_uuid,
                parser_name=parser_name,
                parser_version=document_json.get("version"),
                status="succeeded",
                markdown_key=markdown_key,
                json_key=json_key,
                page_count=page_count,
                processing_time_ms=processing_time_ms,
                metadata_json=metadata,
            )
            session.add(artifact)
            session.flush()
            ledger = Ledger(session, tenant_uuid, company_id, write=True)
            ledger.ingest(current, artifact, markdown)
            current.processing_status = "parsed"
            current.last_error = None
            session.commit()

        return {"source_id": source_id, "status": "parsed"}
    except Exception as exc:
        retry_count = int(getattr(self.request, "retries", 0))
        permanent_failure = isinstance(exc, (MalwareDetectedError, DoclingConversionError))
        should_retry = retry_count < self.max_retries and not permanent_failure
        with Session(sync_engine) as session:
            current = session.scalar(
                select(Source).where(
                    Source.id == source_uuid,
                    Source.tenant_id == tenant_uuid,
                )
            )
            if current is not None:
                current.processing_status = "queued" if should_retry else "failed"
                current.last_error = str(exc)[:1900]
                session.commit()
        logger.exception("Source processing failed for %s", source_id)
        if should_retry:
            raise self.retry(exc=exc, countdown=min(30 * (2**retry_count), 300))
        raise
