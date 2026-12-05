# Changelog

## 0.2.0 - Source ingestion (feature branch)
- Added tenant-scoped source upload, listing, status, artifact-read, and reprocess APIs.
- Added S3-compatible private source and artifact storage.
- Added SHA-256 duplicate detection and basic file signature validation.
- Added Celery + Redis ingestion worker.
- Added Docling Serve V1 synchronous file-conversion adapter.
- Added Markdown and structured JSON parse artifacts.
- Added optional ClamAV INSTREAM scanning.
- Added Docling API compatibility tests and GitHub Actions CI.
- Added V0.2 ingestion docs, migration, and validation tests.

## 0.1.0 - Initial foundation scaffold
- Added FastAPI application and health endpoints.
- Added PostgreSQL async SQLAlchemy foundation and initial Company model.
- Added Alembic migration.
- Added upstream JWT validation and tenant-scoped company CRUD.
- Added Docker Compose development setup.
- Added security, architecture, data model, roadmap, API, and acceptance documentation.
- Added initial tests for JWT validation and tenant isolation.
