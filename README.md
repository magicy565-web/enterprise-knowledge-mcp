# Enterprise Knowledge MCP

A manufacturing-focused enterprise knowledge service. It turns company documents into traceable, reviewable facts that downstream agents can safely consume.

> **Status:** V0.1 foundation scaffold. Document ingestion, Docling, RAGFlow, fact extraction, review workflows, and MCP tools are planned for subsequent milestones and are not implemented in this scaffold.

## Product boundary

This service owns:

- Company and tenant-scoped knowledge records.
- Original source-file metadata and provenance.
- Extracted facts, evidence, conflicts, and knowledge gaps.
- Human verification and version history.
- REST and MCP interfaces for downstream agents.

It does not own market research, buyer-demand research, content strategy, GEO, website design, publishing, or CRM.

## V0.1 implemented

- FastAPI application and OpenAPI docs.
- PostgreSQL async connection and SQLAlchemy models.
- Alembic migration for the initial company table.
- JWT validation using an upstream-issued token.
- Tenant-scoped company create/list/read operations.
- Liveness and database readiness endpoints.
- Docker Compose development deployment.
- Tests for JWT validation and tenant-scoped reads.

## Quick start

1. Copy `.env.example` to `.env` and replace the secrets.
2. Start the service:

   ```bash
   docker compose up -d --build
   ```

3. Open API docs at `http://localhost:8000/docs`.
4. Check health:

   ```bash
   curl http://localhost:8000/health/live
   curl http://localhost:8000/health/ready
   ```

The compose command runs `alembic upgrade head` before starting the API.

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
# Change DATABASE_URL to a reachable PostgreSQL instance.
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
- RAGFlow is a derived retrieval/indexing service, not the source of truth.
- Docling is a replaceable document parsing adapter.
- All tenant-owned database queries must include tenant scope.
- AI-extracted facts are unverified until a human review action changes their state.
- Raw source files are immutable evidence and must survive parser or indexing failures.

See `docs/` for the architecture, data model, security contract, roadmap, and acceptance criteria.
