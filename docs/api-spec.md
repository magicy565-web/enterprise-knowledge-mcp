# API specification

Base path: `/api/v1`. All routes except health checks require a Bearer JWT.

## V0.1 implemented
| Method | Path | Purpose |
|---|---|---|
| POST | `/companies` | Create a company in caller tenant |
| GET | `/companies` | List companies in caller tenant |
| GET | `/companies/{company_id}` | Read one company in caller tenant |

## V0.2 implemented on feature branch
| Method | Path | Purpose |
|---|---|---|
| POST | `/companies/{company_id}/sources` | Upload a source file; 202 for new, 200 for duplicate |
| GET | `/companies/{company_id}/sources` | List sources for a tenant-owned company |
| GET | `/sources/{source_id}` | Read source processing state |
| GET | `/sources/{source_id}/artifact` | Read latest Markdown and structured JSON parse artifact |
| POST | `/sources/{source_id}/reprocess` | Queue another parse attempt |

## Health
| Method | Path | Purpose |
|---|---|---|
| GET | `/health/live` | Process liveness |
| GET | `/health/ready` | Database readiness |

## Planned
- `GET /companies/{company_id}/facts`
- `POST /facts/{fact_id}/review`
- `GET /companies/{company_id}/gaps`
- `GET /companies/{company_id}/questions`
- `POST /questions/{question_id}/answer`
- `GET /companies/{company_id}/search`

Planned endpoints are not implemented in V0.2.
