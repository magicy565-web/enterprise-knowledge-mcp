# API specification

Base path: `/api/v1`. All routes except health checks require a Bearer JWT.

## V0.1 implemented
| Method | Path | Purpose |
|---|---|---|
| POST | `/companies` | Create a company in caller tenant |
| GET | `/companies` | List companies in caller tenant |
| GET | `/companies/{company_id}` | Read one company in caller tenant |

## Health
| Method | Path | Purpose |
|---|---|---|
| GET | `/health/live` | Process liveness |
| GET | `/health/ready` | Database readiness |

## Planned
- `POST /companies/{company_id}/sources`
- `GET /sources/{source_id}`
- `POST /sources/{source_id}/reprocess`
- `GET /jobs/{job_id}`
- `GET /companies/{company_id}/facts`
- `POST /facts/{fact_id}/review`
- `GET /companies/{company_id}/gaps`
- `GET /companies/{company_id}/questions`
- `POST /questions/{question_id}/answer`
- `GET /companies/{company_id}/search`

Planned endpoints are not implemented in V0.1.
