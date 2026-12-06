from dataclasses import dataclass
from uuid import UUID
import jwt
from jwt import InvalidTokenError
from app.core.config import settings

@dataclass(frozen=True, slots=True)
class Principal:
    user_id: UUID
    tenant_id: UUID
    roles: tuple[str, ...] = ()
    company_id: UUID | None = None
    actor_type: str | None = None

def decode_access_token(token: str) -> Principal:
    payload = jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm], issuer=settings.jwt_issuer, audience=settings.jwt_audience, options={'require': ['exp', 'iat', 'sub', 'tenant_id']})
    try:
        user_id = UUID(str(payload['sub']))
        tenant_id = UUID(str(payload['tenant_id']))
        company_id = UUID(str(payload['company_id'])) if 'company_id' in payload else None
        if payload.get('actor_type') == 'employee' and not company_id:
            raise ValueError("Employee tokens must specify the company")
        if payload['aud'] != settings.jwt_audience:
            raise ValueError("A staff API token must have exactly one audience")
    except (ValueError, TypeError, KeyError) as exc:
        raise InvalidTokenError('Invalid identity or company scope in staff token') from exc
    raw_roles = payload.get('roles', [])
    roles = tuple(str(role) for role in raw_roles) if isinstance(raw_roles, list) else ()
    return Principal(user_id, tenant_id, roles, company_id, payload.get('actor_type'))
