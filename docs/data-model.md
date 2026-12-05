# Data model

All tenant-owned records carry `tenant_id`, derived from a validated identity token.

## V0.1: Company
- `id`: UUID primary key
- `tenant_id`: UUID tenant owner
- `name`: required company name
- `industry`: optional industry
- `country`: optional ISO 3166-1 alpha-2 code
- `website`: optional website URL
- `profile_status`: defaults to `collecting`
- `created_at`, `updated_at`: timestamps

## Planned V0.2-V0.4 entities
- **Source:** original file metadata, tenant/company, MIME type, storage URI, SHA-256, parser version, processing state.
- **ParseArtifact:** parser output, Docling version/options, completion state, source reference.
- **Fact:** normalized company/product claim, typed value, unit, qualifiers, verification state, confidence, validity and version.
- **Evidence:** fact-to-source link with page, section, block, table and cell locator.
- **KnowledgeQuestion:** missing/conflicting information request, priority, answer and resolution timestamps.
- **KnowledgeVersion:** company-level version record summarizing reviewed knowledge changes.

Fact states: `DRAFT`, `REVIEW_REQUIRED`, `VERIFIED`, `REJECTED`, `SUPERSEDED`. AI agents cannot promote facts to `VERIFIED`.
