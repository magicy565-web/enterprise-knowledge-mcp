# Acceptance tests

## V0.1
- [ ] API starts with valid configuration.
- [ ] Liveness returns 200 without database.
- [ ] Readiness returns 200 only when PostgreSQL is reachable.
- [ ] Missing Bearer token is rejected.
- [ ] Invalid signature, expiry, issuer, and audience are rejected.
- [ ] Company tenant ID comes from token, not request body.
- [ ] Tenant A cannot read or list Tenant B companies.
- [ ] Migration applies and rolls back.

## V0.2
- [ ] Source migration applies and rolls back on PostgreSQL.
- [ ] Upload requires a valid Bearer token.
- [ ] Upload rejects unsupported extensions and empty files.
- [ ] Upload enforces the configured maximum byte size.
- [ ] PDF/image/audio/video/Office signatures are checked where supported.
- [ ] Company ownership is checked against the authenticated tenant.
- [ ] Same SHA-256 does not duplicate source records within a company.
- [ ] Original files are stored privately in S3-compatible storage.
- [ ] Original files survive parser failure.
- [ ] Celery task state moves queued -> processing -> parsed or failed.
- [ ] Docling client uses the supported V1 POST /v1/convert/file endpoint with target_type=inbody.
- [ ] Docling 4xx validation errors fail permanently; 408, 429, and server errors remain retryable.
- [ ] Parse artifact includes Markdown, structured JSON, parser metadata, and source linkage.
- [ ] Reprocessing does not overwrite prior parse artifacts.
- [ ] Cross-tenant source and artifact reads return 404.
- [ ] ClamAV clean, infected, unavailable, and disabled paths are handled explicitly.

## V0.3
- [ ] Product values preserve units and qualifiers.
- [ ] Facts trace to exact source locations.
- [ ] Candidate facts are never implicitly verified.
- [ ] Re-indexing RAGFlow does not alter authoritative facts.

## V0.4-V0.5
- [ ] Conflicts create review items, not silent overwrites.
- [ ] Missing required knowledge creates actionable questions.
- [ ] Human answers preserve fact history.
- [ ] Every MCP tool enforces tenant scope.
- [ ] Search distinguishes verified and unverified knowledge.
