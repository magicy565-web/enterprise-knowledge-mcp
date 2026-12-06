# Implementation status

## Manufacturing pilot

The pilot adds company-scoped facts and evidence, versioned footwear and stone packs, employee interviews, review history, and a standard MCP reader. See the [synthetic acceptance procedure](manufacturing-pilot.md) for fixtures, commands and real-pilot gates.

## Historical V0.2 baseline

Branch: \`feat/v0.2-multimodal-ingestion\`

### V0.1 implemented
- FastAPI app, route registration, and OpenAPI schema.
- PostgreSQL async SQLAlchemy foundation.
- Company model and initial Alembic migration.
- JWT validation for upstream-issued tokens.
- Tenant-scoped company create/list/read endpoints.
- Liveness and database readiness checks.
- Docker Compose and Dockerfile.
- Initial unit tests and architecture/security documentation.

### V0.2 implemented in code
- Source and ParseArtifact SQLAlchemy models.
- Alembic migration \`0002_sources_parse_artifacts\`.
- S3-compatible object storage adapter.
- Tenant-scoped file upload, source list/read, artifact read, and reprocess routes.
- Extension, size, basic signature validation, safe filename handling, and SHA-256 duplicate detection.
- Celery + Redis ingestion worker.
- Docling Serve V1 synchronous file conversion executed inside the Celery task.
- Markdown and structured JSON artifact persistence.
- ClamAV INSTREAM scanner adapter.
- Unit tests for upload validation, tenant-scoped source queries, and Docling API compatibility.
- GitHub Actions workflow for unit tests, compile checks, and migration SQL validation.

## Verification status

The branch and PR are open. Code has been pushed, but the V0.2 acceptance gate is not yet passed.

Verified from repository inspection:
- Docling adapter uses the documented V1 \`POST /v1/convert/file\` endpoint.
- Celery owns the asynchronous lifecycle; the Docling HTTP call is synchronous.
- The PR has no successful CI result yet.

Still required:
- Wait for and inspect the GitHub Actions run.
- Build API and worker Docker images.
- Start PostgreSQL, Redis, MinIO, and Docling Serve.
- Apply Alembic migrations against a real PostgreSQL instance.
- Upload real PDF and Office files, poll source status, and fetch parse artifacts.
- Verify duplicate upload behavior and cross-tenant access denial.
- Verify ClamAV clean, infected, and unavailable paths.

## Known limitations
- The Docling CPU image is large and is started through the optional Compose profile \`docling\`.
- ClamAV is optional in development; production configuration requires \`CLAMAV_REQUIRED=true\` and a configured scanner.
- No RAGFlow indexing yet.
- No manufacturing fact extraction, evidence linking, conflict detection, or active questioning yet.
- No MCP server tools yet.
- No PostgreSQL Row Level Security yet; application-layer tenant scoping is implemented, and RLS remains a production hardening requirement.

Do not describe V0.2 as production-ready until the live integration and security acceptance checks pass.
