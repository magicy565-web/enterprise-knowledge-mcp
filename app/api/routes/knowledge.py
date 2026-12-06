from typing import Annotated, Literal
from uuid import UUID

import jwt
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.security import HTTPAuthorizationCredentials
from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from app.api.deps import bearer_scheme, get_current_principal, get_db_session
from app.core.config import settings
from app.core.security import Principal
from app.knowledge.extraction import answer_scope
from app.knowledge.ledger import Ledger, StaleReview, today_utc
from app.knowledge.standards import active_packs, identify
from app.services.source_service import get_source, latest_artifact
from app.services.storage import S3ObjectStorage, get_storage

router = APIRouter(tags=["knowledge"])
Database = Annotated[AsyncSession, Depends(get_db_session)]
Actor = Annotated[Principal, Depends(get_current_principal)]
Short = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]


class Scope(BaseModel):
    model_config = ConfigDict(extra="forbid")
    product: Short | None = None
    color: Short | None = None
    size: Short | None = None
    lot: Short | None = None
    site: Short | None = None


class Answer(BaseModel):
    field_id: Short
    scope: Scope = Field(default_factory=Scope)
    answer: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]


class Review(BaseModel):
    proposal: UUID
    decision: Literal["approve", "reject"]
    expected_revision: int = Field(ge=0)
    reason: Short
    evidence_type: Short


class QuotedCandidate(Answer):
    source_id: UUID
    artifact_id: UUID
    line: int = Field(ge=1)
    quote: Annotated[str, StringConstraints(min_length=1, max_length=4000)]


def record(event):
    return {
        "id": event.id,
        "revision": event.revision,
        "field_id": event.field_id,
        "pack_version": event.pack_version,
        "scope": event.scope,
        "kind": event.kind,
        "body": event.body,
        "actor_id": event.actor_id,
        "created_at": event.created_at,
    }


async def run(session, principal, company_id, operation, *, write=False):
    if principal.company_id and company_id != principal.company_id:
        raise HTTPException(404, "Company not found")
    try:
        result = await session.run_sync(
            lambda db: operation(Ledger(db, principal.tenant_id, company_id, write=write))
        )
        if write:
            await session.commit()
        return result
    except LookupError as exc:
        raise HTTPException(404, str(exc)) from exc
    except PermissionError as exc:
        raise HTTPException(403, str(exc)) from exc
    except StaleReview as exc:
        raise HTTPException(409, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@router.get("/standards")
def standards():
    return {key: pack.model_dump() for key, pack in active_packs().items()}


@router.put("/companies/{company_id}/knowledge/industry")
async def select_industry(company_id: UUID, industry: Short, principal: Actor, session: Database):
    def assign(ledger):
        pack = identify(industry)
        industry_fields = any(not e.field_id.startswith("common.") for e in ledger.events)
        if not pack or (industry_fields and identify(ledger.company.industry) != pack):
            raise ValueError("Select a supported industry consistent with the recorded history")
        ledger.company.industry = pack.id
        return {"industry": pack.id, "pack_version": pack.version}

    return await run(session, principal, company_id, assign, write=True)


@router.post("/companies/{company_id}/knowledge/extract/{source_id}")
async def extract_source(
    company_id: UUID,
    source_id: UUID,
    principal: Actor,
    session: Database,
    storage: Annotated[S3ObjectStorage, Depends(get_storage)],
):
    source = await get_source(session, principal, source_id)
    if source is None or source.company_id != company_id:
        raise HTTPException(404, "Source not found")
    artifact = await latest_artifact(session, principal, source_id)
    if not artifact or not artifact.markdown_key:
        raise HTTPException(409, "Parse artifact is not available")
    data = await run_in_threadpool(storage.get_bytes, artifact.markdown_key)

    def ingest(ledger):
        ledger.ingest(source, artifact, data.decode("utf-8"))
        return {"revision": ledger.revision, "industry": ledger.company.industry}

    return await run(session, principal, company_id, ingest, write=True)


@router.get("/companies/{company_id}/knowledge/history")
async def history(company_id: UUID, principal: Actor, session: Database):
    return await run(
        session,
        principal,
        company_id,
        lambda log: {"revision": log.revision, "events": [record(e) for e in log.events]},
    )


@router.post("/companies/{company_id}/knowledge/candidates")
async def propose(
    company_id: UUID,
    payload: QuotedCandidate,
    principal: Actor,
    session: Database,
    storage: Annotated[S3ObjectStorage, Depends(get_storage)],
):
    """Ground an agent's proposed reading in a stored, company-owned artifact."""
    source = await get_source(session, principal, payload.source_id)
    if source is None or source.company_id != company_id:
        raise HTTPException(404, "Source not found")
    artifact = await latest_artifact(session, principal, source.id, payload.artifact_id)
    if artifact is None or not artifact.markdown_key:
        raise HTTPException(404, "Artifact not found")
    content = await run_in_threadpool(storage.get_bytes, artifact.markdown_key)
    lines = content.decode("utf-8").splitlines()
    if (
        payload.line > len(lines)
        or payload.quote not in lines[payload.line - 1]
        or payload.answer not in payload.quote
    ):
        raise HTTPException(422, "Quote and value must match the specified source line")

    def add(ledger):
        field, version = ledger.field(payload.field_id)
        subject = answer_scope(field, payload.scope.model_dump(exclude_none=True))
        return record(
            ledger.append(
                "propose",
                field.field_id,
                version,
                subject,
                {
                    "value": field.parse(payload.answer),
                    "evidence": {
                        "kind": "document",
                        "source_id": str(source.id),
                        "artifact_id": str(artifact.id),
                        "sha256": source.sha256,
                        "line": payload.line,
                        "quote": payload.quote,
                    },
                },
                principal.user_id,
            )
        )

    return await run(session, principal, company_id, add, write=True)


@router.get("/companies/{company_id}/knowledge/interview")
async def interview(
    company_id: UUID,
    principal: Actor,
    session: Database,
    scope: Annotated[Scope, Depends()],
    owner: Short | None = None,
    status: Literal["missing", "conflict", "expired", "unverified"] | None = None,
    offset: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 5,
):
    def questions(ledger):
        gaps = ledger.gaps(scope.model_dump(exclude_none=True), today_utc(), owner)
        if status:
            gaps = [g for g in gaps if g["status"] == status]
        return {
            "revision": ledger.revision,
            "gap_count": len(gaps),
            "questions": gaps[offset : offset + limit],
        }

    return await run(session, principal, company_id, questions)


def require_employee(principal: Principal, company_id: UUID):
    if principal.company_id != company_id or principal.actor_type != "employee":
        raise HTTPException(403, "A company-bound employee identity is required")


@router.post("/companies/{company_id}/knowledge/answers")
async def answer(company_id: UUID, payload: Answer, principal: Actor, session: Database):
    require_employee(principal, company_id)
    return await run(
        session,
        principal,
        company_id,
        lambda ledger: record(
            ledger.answer(
                payload.field_id,
                payload.scope.model_dump(exclude_none=True),
                payload.answer,
                principal.user_id,
            )
        ),
        write=True,
    )


@router.post("/companies/{company_id}/knowledge/reviews")
async def review(company_id: UUID, payload: Review, principal: Actor, session: Database):
    require_employee(principal, company_id)
    return await run(
        session,
        principal,
        company_id,
        lambda ledger: record(
            ledger.decide(
                payload.proposal,
                payload.decision,
                payload.expected_revision,
                payload.reason,
                principal.user_id,
                principal.roles,
                payload.evidence_type,
            )
        ),
        write=True,
    )


@router.get("/knowledge/published")
async def published(
    session: Database,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    field_id: Short | None = None,
):
    """Downstream grant fixes one tenant, one company and an explicit field allowlist."""
    if not credentials:
        raise HTTPException(401, "Knowledge read token required")
    try:
        payload = jwt.decode(
            credentials.credentials,
            settings.jwt_secret,
            algorithms=[settings.jwt_algorithm],
            issuer=settings.jwt_issuer,
            audience=settings.jwt_audience + "/knowledge",
            options={"require": ["exp", "iat", "sub", "tenant_id", "company_id", "fields"]},
        )
        if payload["aud"] != settings.jwt_audience + "/knowledge":
            raise ValueError("Invalid audience")
        tenant, company, user = (UUID(str(payload[k])) for k in ("tenant_id", "company_id", "sub"))
        fields = payload["fields"]
        if not isinstance(fields, list) or not all(isinstance(v, str) for v in fields):
            raise ValueError("Invalid field grant")
    except (ValueError, TypeError, jwt.InvalidTokenError) as exc:
        raise HTTPException(401, "Invalid knowledge read token") from exc
    allowed = set(fields)
    if field_id:
        allowed &= {field_id}
    return await run(
        session,
        Principal(user, tenant, company_id=company),
        company,
        lambda ledger: {"company_id": company, "facts": ledger.published(allowed, today_utc())},
    )
