# Architecture

## Design principles
- PostgreSQL is the authoritative store for facts and provenance.
- RAGFlow is a derived retrieval/indexing service, never the source of truth.
- Docling is a replaceable parsing adapter.
- Tenant identity comes from a validated upstream JWT.
- Every tenant-owned query is explicitly scoped by tenant ID.
- AI-extracted facts remain unverified until human review.
- Original source files are immutable and survive parse/index failures.

## Planned ingestion flow
Upload -> private object storage -> checksum/deduplication -> Docling parsing -> parse artifact -> manufacturing fact extraction -> evidence linking -> conflict/gap analysis -> human review -> RAGFlow indexing.

## Service boundaries
This MCP owns company knowledge, facts, evidence, source provenance, review, and knowledge search. It does not own buyer research, content strategy, GEO, website editing, publishing, or CRM.

## Integration
Downstream agents call this service through REST and MCP. PostgreSQL provides authoritative facts; RAGFlow provides retrieval over indexed documents. Responses must preserve verification state and evidence references.
