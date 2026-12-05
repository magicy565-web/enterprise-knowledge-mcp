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
- [ ] Original files survive parser failure.
- [ ] Same SHA-256 does not duplicate source records within company.
- [ ] Upload size/type limits are enforced.
- [ ] Parse jobs retry without duplicate artifacts.
- [ ] Parser output retains page/block/table locators.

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
