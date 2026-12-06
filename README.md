# Enterprise Knowledge MCP

A manufacturing-focused enterprise knowledge service. It turns company documents into traceable, reviewable facts that downstream agents can safely consume.

The manufacturing pilot builds on the V0.2 ingestion branch. Six fictional factories exercise source evidence, targeted employee interviews, human review and field-scoped MCP queries. See the [pilot walkthrough and acceptance commands](docs/manufacturing-pilot.md).

## Product boundary

This service owns:

- Company and tenant-scoped knowledge records.
- Original source-file metadata and provenance.
- Document ingestion and parse artifacts.
- Extracted facts, source evidence, conflicts, and knowledge gaps.
- Employee interviews, human verification and revision history.
- REST workflows and a read-only MCP query for downstream agents.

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
- File extension, size, safe filename, and basic signature validation.
- SHA-256 duplicate detection per tenant/company.
- Private S3-compatible object storage adapter (MinIO in Compose).
- Celery + Redis ingestion queue.
- ClamAV INSTREAM scanner integration (optional in development; required by production configuration).
- Docling Serve V1 synchronous file-conversion adapter, executed asynchronously by Celery.
- Markdown and structured JSON parse artifacts stored in object storage.
- Source status, error tracking, and reprocessing endpoint.
- Unit tests for upload validation, tenant scoping, and Docling API compatibility.

### Manufacturing knowledge pilot

The common schema and versioned footwear and natural stone packs drive extraction, interview questions and review requirements. Uploads generate candidates. Employees can trace a quote to its precise parse artifact and original file, answer missing questions and confirm or reject proposals. Approved facts within a downstream agent's company and field grant are available through the standard MCP stdio tool.

## Quick start

1. Copy \`.env.example\` to \`.env\`.
2. Change \`POSTGRES_PASSWORD\`, \`S3_SECRET_KEY\`, and \`JWT_SECRET\`.
3. Start the API, database, worker, Redis, MinIO, and Docling parser together:

   \`\`\`bash
   docker compose --profile docling up -d --build
   \`\`\`

4. Open API docs at \`http://localhost:8000/docs\`.

The Docling CPU image is large. For GPU deployments, select a matching official Docling Serve image and configure its runtime separately.

To enable malware scanning, set \`CLAMAV_HOST=clamav\` and \`CLAMAV_REQUIRED=true\`, then start:

\`\`\`bash
docker compose --profile docling --profile security up -d --build
\`\`\`

Production deployments must use unique secrets and require ClamAV scanning.

See [docs/ingestion.md](docs/ingestion.md) for service setup, API details, and status semantics.

## Authentication contract

The API expects a Bearer JWT issued by the platform's identity provider. Required claims:

- \`sub\`: user UUID
- \`tenant_id\`: tenant UUID
- \`iat\`: issued-at timestamp
- \`exp\`: expiry timestamp
- \`iss\`: configured issuer
- \`aud\`: configured audience

This repository intentionally does not implement user registration or token issuance. The production identity provider must sign tokens with the configured secret/key and matching claims.

## Local development

\`\`\`bash
python -m venv .venv
. .venv/bin/activate
pip install -e '.[test,dev]'
cp .env.example .env
# Set DATABASE_URL to a reachable PostgreSQL instance.
alembic upgrade head
uvicorn app.main:app --reload
\`\`\`

Run checks:

\`\`\`bash
pytest -q
python -m compileall -q app migrations tests
\`\`\`

## Architecture decisions

- PostgreSQL is the authoritative store for business facts and provenance.
- Original files and parse artifacts live in private S3-compatible storage.
- Docling is a replaceable document parsing adapter.
- Celery owns the public asynchronous job lifecycle; Docling's V1 file endpoint is synchronous.
- RAGFlow will be a derived retrieval/indexing service, not the source of truth.
- All tenant-owned database queries must include tenant scope.
- AI-extracted facts must remain unverified until a human review action confirms them.
- Raw source files are immutable evidence and must survive parser or indexing failures.

See \`docs/\` for the architecture, data model, security contract, ingestion workflow, roadmap, and acceptance criteria.
