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

def decode_access_token(token: str) -> Principal:
    payload = jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm], issuer=settings.jwt_issuer, audience=settings.jwt_audience, options={'require': ['exp', 'iat', 'sub', 'tenant_id']})
    try:
        user_id = UUID(str(payload['sub']))
        tenant_id = UUID(str(payload['tenant_id']))
    except (ValueError, TypeError, KeyError) as exc:
        raise InvalidTokenError('JWT subject and tenant_id must be UUIDs') from exc
    raw_roles = payload.get('roles', [])
    roles = tuple(str(role) for role in raw_roles) if isinstance(raw_roles, list) else ()
    return Principal(user_id=user_id, tenant_id=tenant_id, roles=roles)
