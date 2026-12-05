from datetime import datetime, timedelta, timezone
from uuid import uuid4
import jwt
import pytest
from jwt import InvalidTokenError
from app.core.config import settings
from app.core.security import decode_access_token

def token(**overrides):
    now = datetime.now(timezone.utc)
    payload = {'sub': str(uuid4()), 'tenant_id': str(uuid4()), 'iat': now, 'exp': now + timedelta(minutes=5), 'iss': settings.jwt_issuer, 'aud': settings.jwt_audience}
    payload.update(overrides)
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)

def test_valid_token_extracts_principal():
    principal = decode_access_token(token())
    assert principal.user_id
    assert principal.tenant_id

def test_invalid_signature_rejected():
    now = datetime.now(timezone.utc)
    payload = {'sub': str(uuid4()), 'tenant_id': str(uuid4()), 'iat': now, 'exp': now + timedelta(minutes=5), 'iss': settings.jwt_issuer, 'aud': settings.jwt_audience}
    signed = jwt.encode(payload, 'wrong-secret', algorithm=settings.jwt_algorithm)
    with pytest.raises(InvalidTokenError):
        decode_access_token(signed)
