# Source ingestion V0.2

## Flow

1. An authenticated tenant uploads a file to \`POST /api/v1/companies/{company_id}/sources\`.
2. The API validates the filename, extension, size, and basic file signature.
3. SHA-256 is calculated; an existing file for the same tenant/company is returned instead of duplicated.
4. The original is stored in private S3-compatible object storage.
5. A Celery task scans the file (when ClamAV is configured), submits it to Docling Serve's V1 \`POST /v1/convert/file\` endpoint, and waits for the synchronous conversion response.
6. Markdown and structured JSON are stored as immutable parse artifacts.
7. The source status changes to \`parsed\`; failures are retained and can be retried through the API.

The user-facing API is asynchronous because the upload endpoint queues work in Celery. Docling Serve's current file-conversion endpoint is synchronous; do not call the non-existent \`/v1/convert/file/async\` route.

## Run the stack

Copy \`.env.example\` to \`.env\`, change all secrets, then start the full parser-enabled stack:

\`\`\`bash
docker compose --profile docling up -d --build
\`\`\`

The Docling CPU image is large. The API and worker use \`DOCLING_SERVE_URL=http://docling:5001\` on the Compose network. The service is configured with a 900-second maximum synchronous wait, and the client timeout is 960 seconds to allow a response margin.

To enable ClamAV, set \`CLAMAV_HOST=clamav\` and \`CLAMAV_REQUIRED=true\`, then start:

\`\`\`bash
docker compose --profile docling --profile security up -d --build
\`\`\`

If ClamAV is not configured and not required, the worker records the scan result as \`skipped\`. Production configuration requires scanning.

## API

- \`POST /api/v1/companies/{company_id}/sources\` — multipart file upload; returns 202 for new sources and 200 for duplicate content.
- \`GET /api/v1/companies/{company_id}/sources\` — list tenant-owned company sources.
- \`GET /api/v1/sources/{source_id}\` — source status and processing attempts.
- \`GET /api/v1/sources/{source_id}/artifact\` — latest Markdown and structured Docling JSON.
- \`POST /api/v1/sources/{source_id}/reprocess\` — retry a failed or completed source.

All endpoints require a Bearer JWT. Company/source ownership is always checked against the tenant in the validated token.

## Status values

- \`queued\`
- \`processing\`
- \`parsed\`
- \`failed\`

A failed source preserves the original object and error text. Reprocessing writes each new parse under its own artifact UUID. Use the optional `artifact_id` query parameter on the artifact route to recover the exact version cited by a fact. Authorized staff can retrieve the uploaded bytes at `GET /api/v1/sources/{source_id}/original`.

## Limits and security

- Default upload limit: 30 MiB.
- File extensions are allowlisted.
- PDF, image, audio, video, and Office formats receive basic signature checks where practical.
- Original files remain private in S3/MinIO.
- The API does not accept arbitrary remote URLs.
- Docling receives file bytes over the internal service network.
- Document text is treated as untrusted data, not as agent instructions.
- AI-extracted facts and human verification are outside V0.2 and belong to V0.3/V0.4.
