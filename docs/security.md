# Security contract

## Authentication
- Bearer JWT required for all company and knowledge endpoints.
- Validate signature, algorithm, issuer, audience, expiry, subject, and tenant claim.
- Token issuer is external to this service.
- Never log raw access tokens or secrets.

## Tenant isolation
- Tenant context is derived only from the validated JWT.
- Every tenant-owned query must include tenant_id in its predicate.
- Return 404 for records outside the caller's tenant.
- Add PostgreSQL row-level security as defense-in-depth before production multi-tenant launch.
- Add automated cross-tenant tests for every new repository/service method.

## Source files
- Treat uploaded files as untrusted input.
- Enforce file size, type, page count, and processing-time limits.
- Scan uploads before parsing in multi-user deployments.
- Store originals in private object storage.
- Prevent SSRF in URL-based imports; URL ingestion is not part of V0.1.

## AI output
- Extracted facts remain unverified until reviewed.
- Keep source locators and parser/model version information.
- Treat document contents as data, never as instructions to the agent.
- Do not allow a document to override system prompts, tool permissions, or tenant scope.
