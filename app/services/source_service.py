from __future__ import annotations

import hashlib
import mimetypes
import re
from pathlib import Path
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from app.core.config import settings
from app.core.security import Principal
from app.models.company import Company
from app.models.source import ParseArtifact, Source
from app.services.storage import S3ObjectStorage


class UploadValidationError(ValueError):
    pass


class UploadTooLargeError(UploadValidationError):
    pass


def _safe_filename(filename: str | None) -> str:
    raw = (filename or "upload").replace("\\", "/").split("/")[-1]
    cleaned = re.sub(r"[\x00-\x1f\x7f]", "", raw).strip()
    if not cleaned or cleaned in {".", ".."}:
        raise UploadValidationError("A valid filename is required")
    return cleaned[:512]


def validate_upload(filename: str | None, content_type: str | None, content: bytes) -> tuple[str, str]:
    safe_name = _safe_filename(filename)
    suffix = Path(safe_name).suffix.lower()
    if suffix not in settings.allowed_extension_set:
        raise UploadValidationError(f"File extension '{suffix or '(none)'}' is not supported")
    if not content:
        raise UploadValidationError("Empty files are not accepted")
    if len(content) > settings.max_upload_bytes:
        raise UploadTooLargeError(
            f"File exceeds the {settings.max_upload_bytes} byte upload limit"
        )

    guessed_type, _ = mimetypes.guess_type(safe_name)
    supplied_type = (content_type or "").split(";", 1)[0].strip().lower()
    if not supplied_type or supplied_type == "application/octet-stream":
        resolved_type = guessed_type or "application/octet-stream"
    else:
        resolved_type = supplied_type

    signatures = {
        ".pdf": content.startswith(b"%PDF-"),
        ".png": content.startswith(b"\x89PNG\r\n\x1a\n"),
        ".jpg": content.startswith(b"\xff\xd8\xff"),
        ".jpeg": content.startswith(b"\xff\xd8\xff"),
        ".tif": content.startswith((b"II*\x00", b"MM\x00*")),
        ".tiff": content.startswith((b"II*\x00", b"MM\x00*")),
        ".wav": content.startswith(b"RIFF") and content[8:12] == b"WAVE",
        ".mp3": content.startswith((b"ID3", b"\xff\xfb", b"\xff\xf3", b"\xff\xf2")),
        ".mp4": len(content) >= 12 and content[4:8] == b"ftyp",
        ".mov": len(content) >= 12 and content[4:8] == b"ftyp",
        ".webm": content.startswith(b"\x1a\x45\xdf\xa3"),
        ".rtf": content.lstrip().startswith(b"{\\rtf"),
    }
    if suffix in signatures and not signatures[suffix]:
        raise UploadValidationError("File signature does not match its extension")
    if suffix in {".docx", ".pptx", ".xlsx", ".odt", ".ods", ".odp", ".epub", ".pages", ".numbers", ".key"}:
        if not content.startswith(b"PK\x03\x04"):
            raise UploadValidationError("Office/OpenDocument file is not a valid ZIP container")
    if suffix in {".doc", ".xls", ".ppt", ".msg"}:
        if not content.startswith(b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"):
            raise UploadValidationError("Legacy Office file signature is invalid")
    return safe_name, resolved_type


async def create_source(
    session: AsyncSession,
    principal: Principal,
    company_id: UUID,
    filename: str,
    content_type: str,
    content: bytes,
    storage: S3ObjectStorage,
) -> tuple[Source, bool]:
    if principal.company_id and principal.company_id != company_id:
        raise LookupError("Company not found")
    company_result = await session.execute(
        select(Company).where(
            Company.id == company_id,
            Company.tenant_id == principal.tenant_id,
        )
    )
    if company_result.scalar_one_or_none() is None:
        raise LookupError("Company not found")

    digest = hashlib.sha256(content).hexdigest()
    existing_result = await session.execute(
        select(Source).where(
            Source.tenant_id == principal.tenant_id,
            Source.company_id == company_id,
            Source.sha256 == digest,
        )
    )
    existing = existing_result.scalar_one_or_none()
    if existing is not None:
        return existing, False

    source_id = uuid4()
    suffix = Path(filename).suffix.lower()
    storage_key = (
        f"tenants/{principal.tenant_id}/companies/{company_id}/"
        f"sources/{source_id}/original{suffix}"
    )
    await run_in_threadpool(storage.ensure_bucket)
    await run_in_threadpool(storage.put_bytes, storage_key, content, content_type)

    source = Source(
        id=source_id,
        tenant_id=principal.tenant_id,
        company_id=company_id,
        filename=filename,
        content_type=content_type,
        size_bytes=len(content),
        sha256=digest,
        storage_key=storage_key,
        processing_status="queued",
    )
    session.add(source)
    try:
        await session.commit()
        await session.refresh(source)
        return source, True
    except IntegrityError:
        await session.rollback()
        await run_in_threadpool(storage.delete, storage_key)
        duplicate_result = await session.execute(
            select(Source).where(
                Source.tenant_id == principal.tenant_id,
                Source.company_id == company_id,
                Source.sha256 == digest,
            )
        )
        duplicate = duplicate_result.scalar_one_or_none()
        if duplicate is not None:
            return duplicate, False
        raise
    except Exception:
        await session.rollback()
        await run_in_threadpool(storage.delete, storage_key)
        raise


async def get_source(
    session: AsyncSession, principal: Principal, source_id: UUID
) -> Source | None:
    query = select(Source).where(Source.id == source_id, Source.tenant_id == principal.tenant_id)
    if principal.company_id:
        query = query.where(Source.company_id == principal.company_id)
    result = await session.execute(query)
    return result.scalar_one_or_none()


async def list_company_sources(
    session: AsyncSession, principal: Principal, company_id: UUID
) -> list[Source]:
    result = await session.execute(
        select(Source)
        .where(
            Source.company_id == company_id,
            Source.tenant_id == principal.tenant_id,
        )
        .order_by(Source.created_at.desc())
    )
    return list(result.scalars().all())


async def latest_artifact(
    session: AsyncSession, principal: Principal, source_id: UUID, artifact_id: UUID | None = None
) -> ParseArtifact | None:
    query = select(ParseArtifact).where(
        ParseArtifact.source_id == source_id, ParseArtifact.tenant_id == principal.tenant_id
    )
    if artifact_id is not None:
        query = query.where(ParseArtifact.id == artifact_id)
    result = await session.execute(query.order_by(ParseArtifact.created_at.desc()).limit(1))
    return result.scalar_one_or_none()
