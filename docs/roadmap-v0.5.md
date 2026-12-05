# Roadmap V0.1-V0.5

## V0.1 - Foundation
**Implemented**
- FastAPI project and OpenAPI docs.
- PostgreSQL and SQLAlchemy async foundation.
- Initial Company model and Alembic migration.
- JWT validation and tenant-scoped company operations.
- Liveness/readiness checks, Docker Compose, tests, and security documentation.

## V0.2 - Source ingestion
**Implemented in \`feat/v0.2-multimodal-ingestion\`; pending CI and live integration acceptance**
- Source and ParseArtifact models.
- Private S3-compatible object storage adapter.
- Upload API with file size/type/signature limits.
- SHA-256 duplicate detection.
- Docling Serve V1 synchronous file-conversion adapter, run asynchronously by Celery.
- PDF, Office, image, audio, and video format allowlist.
- Celery + Redis processing queue.
- Optional ClamAV scanning.
- Retry-safe processing state and reprocess endpoint.
- Markdown and structured JSON artifact persistence.

## V0.3 - Manufacturing knowledge extraction
- Manufacturing taxonomy and extensible fact schema.
- Company, factory, product, material, process, equipment, capacity, quality, certification, MOQ, lead-time, packaging, and export facts.
- Fact and Evidence persistence with page/block/table-cell provenance.
- Model and prompt version tracking.
- RAGFlow dataset/index adapter.

## V0.4 - Review and active learning
- Fact review workflow.
- Duplicate and conflict detection.
- Knowledge completeness rules and prioritized follow-up questions.
- Human answer capture, superseding facts, knowledge versions, and audit log.

## V0.5 - MCP and integration
- Official MCP server.
- Tools for company profile, product profile, knowledge search, evidence, gaps, and pending questions.
- Strict tenant authorization for every MCP tool.
- Website Builder and Content Strategy integration contracts.
- End-to-end evaluation on real factory source packs.

## Release gate
Do not label a milestone complete based only on committed code. Each milestone requires automated tests, integration tests, documented limitations, and acceptance evidence.
