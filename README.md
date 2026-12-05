# Enterprise Knowledge MCP

A manufacturing-focused enterprise knowledge service. It turns company documents into traceable, reviewable facts that downstream agents can safely consume.

> **Current milestone:** V0.2 source ingestion is implemented on the `feat/v0.2-multimodal-ingestion` branch. It is not yet merged into `main`. Docker integration and live Docling/MinIO/Redis tests remain to be verified.

## Product boundary

This service owns:

- Company and tenant-scoped knowledge records.
- Original source-file metadata and provenance.
- Document ingestion and parse artifacts.
- Extracted facts, evidence, conflicts, and knowledge gaps (planned).
- Human verification and version history (planned).
- REST and MCP interfaces for downstream agents (MCP planned).

It does not own market research, buyer-demand research, content strategy, GEO, website design, publishing, or CRM.

## Implemented

### V0.1 foundation
- FastAPI application and OpenAPI docs.
- PostgreSQL async connection and SQLAlchemy models.
- Alembic migration for companies.
- JWT validation using an upstream-issued token.
- Tenant-scoped company create/list/read operations.
- Liveness and database readiness endpoints.
- Docker Compose development deployment.
- Initial tests for JWT validation and tenant-scoped reads.

### V0.2 source ingestion
- Tenant-scoped source upload and listing APIs.
- File extension, size, and basic signature validation.
- SHA-256 duplicate detection per tenant/company.
- Private S3-compatible object storage adapter (MinIO in Compose).
- Celery + Redis ingestion queue.
- ClamAV INSTREAM scanner integration (optional in development; require it in production).
- Docling Serve async conversion adapter with task polling.
- Markdown and structured JSON parse artifacts stored in object storage.
- Source status, error tracking, and reprocessing endpoint.

V0.2 does not yet extract manufacturing facts or build a RAGFlow index. Those are V0.3.

## Quick start

1. Copy `.env.example` to `.env`.
2. Change `POSTGRES_PASSWORD`, `S3_SECRET_KEY`, and `JWT_SECRET`.
3. Start the base services:

   ```bash
   docker compose up -d --build
   ```

4. Start the Docling CPU parser (large image download):

   ```bash
   docker compose --profile docling up -d
   ```

5. Open API docs at `http://localhost:8000/docs`.

To enable malware scanning, set `CLAMAV_HOST=clamav` and `CLAMAV_REQUIRED=true`, then start `docker compose --profile security up -d`. Production deployments should require scanning.

See [docs/ingestion.md](docs/ingestion.md) for service setup, API details, and status semantics.

## Authentication contract

The API expects a Bearer JWT issued by the platform's identity provider. Required claims:

- `sub`: user UUID
- `tenant_id`: tenant UUID
- `iat`: issued-at timestamp
- `exp`: expiry timestamp
- `iss`: configured issuer
- `aud`: configured audience

This repository intentionally does not implement user registration or token issuance. The production identity provider must sign tokens with the configured secret/key and matching claims.

## Local development

```bash
python -m venv .venv
. .venv/bin/activate
pip install -e '.[test,dev]'
cp .env.example .env
# Set DATABASE_URL to a reachable PostgreSQL instance.
alembic upgrade head
uvicorn app.main:app --reload
```

Run checks:

```bash
pytest -q
ruff check .
```

## Architecture decisions

- PostgreSQL is the authoritative store for business facts and provenance.
- Original files and parse artifacts live in private S3-compatible storage.
- Docling is a replaceable document parsing adapter.
- RAGFlow will be a derived retrieval/indexing service, not the source of truth.
- All tenant-owned database queries must include tenant scope.
- AI-extracted facts must remain unverified until a human review action confirms them.
- Raw source files are immutable evidence and must survive parser or indexing failures.

See `docs/` for the architecture, data model, security contract, ingestion workflow, roadmap, and acceptance criteria.
