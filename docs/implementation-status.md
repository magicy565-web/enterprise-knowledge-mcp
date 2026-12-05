# Implementation status

## Current snapshot: V0.2 implementation on feature branch

Branch: `feat/v0.2-multimodal-ingestion`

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
- Alembic migration `0002_sources_parse_artifacts`.
- S3-compatible object storage adapter.
- Tenant-scoped file upload, source list/read, artifact read, and reprocess routes.
- Extension, size, basic signature validation, and SHA-256 duplicate detection.
- Celery + Redis ingestion worker.
- Docling Serve async file conversion and task polling.
- Markdown and structured JSON artifact persistence.
- ClamAV INSTREAM scanner adapter.
- V0.2 ingestion documentation and validation tests.

## Verification status

Previously reported V0.1 unit tests: 6 passed in the generation environment.

V0.2 has not yet been verified with a live Docker Compose stack. The following remain required before calling V0.2 accepted:
- Run the full pytest suite against the feature branch.
- Run Ruff and Python compile checks.
- Build API and worker Docker images.
- Start PostgreSQL, Redis, MinIO, and Docling Serve.
- Apply Alembic migrations against a real PostgreSQL instance.
- Upload a real PDF and Office file, poll source status, and fetch the parse artifact.
- Verify duplicate upload behavior and cross-tenant access denial.
- Verify ClamAV clean, infected, and unavailable paths.

## Known limitations
- The Docling CPU image is large and is started through the optional Compose profile `docling`.
- ClamAV is optional in development; production must set `CLAMAV_REQUIRED=true` and configure a scanner.
- No RAGFlow indexing yet.
- No manufacturing fact extraction, evidence linking, conflict detection, or active questioning yet.
- No MCP server tools yet.
- No PostgreSQL Row Level Security yet; application-layer tenant scoping is implemented, and RLS remains a production hardening requirement.

Do not describe V0.2 as production-ready until the live integration and security acceptance checks pass.
