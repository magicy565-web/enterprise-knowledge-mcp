from __future__ import annotations

import json
from urllib.parse import quote
from uuid import UUID

from fastapi import APIRouter, Depends, File, HTTPException, Response, UploadFile, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from app.api.deps import get_current_principal, get_db_session
from app.core.config import settings
from app.core.security import Principal
from app.models.company import Company
from app.models.source import Source
from app.schemas.source import ParseArtifactRead, SourceRead
from app.services.source_service import (
    UploadTooLargeError,
    UploadValidationError,
    create_source,
    get_source,
    latest_artifact,
    list_company_sources,
    validate_upload,
)
from app.services.storage import S3ObjectStorage, get_storage
from app.workers.tasks import process_source

router = APIRouter(tags=["sources"])


def _enqueue(source: Source) -> None:
    try:
        process_source.delay(str(source.id), str(source.tenant_id))
    except Exception as exc:
        source.processing_status = "failed"
        source.last_error = f"Unable to enqueue ingestion task: {exc}"[:1900]
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Ingestion queue is unavailable; retry the source from its status endpoint",
        ) from exc


@router.post(
    "/companies/{company_id}/sources",
    response_model=SourceRead,
    status_code=status.HTTP_202_ACCEPTED,
)
async def upload_company_source(
    company_id: UUID,
    response: Response,
    file: UploadFile = File(...),
    principal: Principal = Depends(get_current_principal),
    session: AsyncSession = Depends(get_db_session),
    storage: S3ObjectStorage = Depends(get_storage),
):
    content = await file.read(settings.max_upload_bytes + 1)
    try:
        filename, content_type = validate_upload(file.filename, file.content_type, content)
    except UploadTooLargeError as exc:
        raise HTTPException(status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, detail=str(exc)) from exc
    except UploadValidationError as exc:
        raise HTTPException(status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, detail=str(exc)) from exc
    finally:
        await file.close()

    try:
        source, created = await create_source(
            session=session,
            principal=principal,
            company_id=company_id,
            filename=filename,
            content_type=content_type,
            content=content,
            storage=storage,
        )
    except LookupError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Company not found") from exc

    if not created:
        response.status_code = status.HTTP_200_OK
        return source

    try:
        _enqueue(source)
        await session.commit()
        await session.refresh(source)
    except HTTPException:
        await session.commit()
        raise
    return source


@router.get("/companies/{company_id}/sources", response_model=list[SourceRead])
async def list_sources(
    company_id: UUID,
    principal: Principal = Depends(get_current_principal),
    session: AsyncSession = Depends(get_db_session),
):
    if principal.company_id and principal.company_id != company_id:
        raise HTTPException(404, "Company not found")
    company_result = await session.execute(
        select(Company).where(
            Company.id == company_id,
            Company.tenant_id == principal.tenant_id,
        )
    )
    if company_result.scalar_one_or_none() is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Company not found")
    return await list_company_sources(session, principal, company_id)


@router.get("/sources/{source_id}", response_model=SourceRead)
async def read_source(
    source_id: UUID,
    principal: Principal = Depends(get_current_principal),
    session: AsyncSession = Depends(get_db_session),
):
    source = await get_source(session, principal, source_id)
    if source is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Source not found")
    return source


@router.get("/sources/{source_id}/original")
async def original_file(
    source_id: UUID,
    principal: Principal = Depends(get_current_principal),
    session: AsyncSession = Depends(get_db_session),
    storage: S3ObjectStorage = Depends(get_storage),
):
    source = await get_source(session, principal, source_id)
    if source is None:
        raise HTTPException(404, "Source not found")
    content = await run_in_threadpool(storage.get_bytes, source.storage_key)
    return Response(content, media_type="application/octet-stream", headers={
        "Content-Disposition": "attachment; filename*=UTF-8''" + quote(source.filename, safe=""),
        "Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff",
    })


@router.get("/sources/{source_id}/artifact", response_model=ParseArtifactRead)
async def read_source_artifact(
    source_id: UUID,
    principal: Principal = Depends(get_current_principal),
    session: AsyncSession = Depends(get_db_session),
    storage: S3ObjectStorage = Depends(get_storage),
    artifact_id: UUID | None = None,
):
    source = await get_source(session, principal, source_id)
    if source is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Source not found")
    artifact = await latest_artifact(session, principal, source_id, artifact_id)
    if artifact is None and artifact_id is not None:
        raise HTTPException(404, "Parse artifact not found")
    if artifact is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Source has no completed parse artifact (status: {source.processing_status})",
        )

    markdown = None
    document_json = None
    if artifact.markdown_key:
        raw_markdown = await run_in_threadpool(storage.get_bytes, artifact.markdown_key)
        markdown = raw_markdown.decode("utf-8", errors="replace")
    if artifact.json_key:
        raw_json = await run_in_threadpool(storage.get_bytes, artifact.json_key)
        document_json = json.loads(raw_json.decode("utf-8"))

    return ParseArtifactRead(
        id=artifact.id,
        source_id=artifact.source_id,
        parser_name=artifact.parser_name,
        parser_version=artifact.parser_version,
        status=artifact.status,
        page_count=artifact.page_count,
        processing_time_ms=artifact.processing_time_ms,
        created_at=artifact.created_at,
        markdown=markdown,
        document_json=document_json,
    )


@router.post("/sources/{source_id}/reprocess", response_model=SourceRead)
async def reprocess_source(
    source_id: UUID,
    principal: Principal = Depends(get_current_principal),
    session: AsyncSession = Depends(get_db_session),
):
    source = await get_source(session, principal, source_id)
    if source is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Source not found")
    if source.processing_status in {"queued", "processing"}:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Source cannot be reprocessed while status is {source.processing_status}",
        )
    source.processing_status = "queued"
    source.last_error = None
    await session.commit()
    try:
        _enqueue(source)
        await session.commit()
        await session.refresh(source)
    except HTTPException:
        await session.commit()
        raise
    return source
