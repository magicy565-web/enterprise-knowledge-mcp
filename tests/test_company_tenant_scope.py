from datetime import datetime, timezone
from uuid import uuid4
from unittest.mock import AsyncMock, MagicMock
import pytest
from app.core.security import Principal
from app.models.company import Company
from app.schemas.company import CompanyCreate
from app.services.company_service import create_company, get_company, list_companies

@pytest.mark.asyncio
async def test_create_company_uses_principal_tenant():
    tenant_id = uuid4()
    principal = Principal(user_id=uuid4(), tenant_id=tenant_id)
    session = AsyncMock()
    session.add = MagicMock()
    session.refresh = AsyncMock(side_effect=lambda obj: setattr(obj, 'created_at', datetime.now(timezone.utc)))
    company = await create_company(session, principal, CompanyCreate(name=' Factory '))
    assert company.tenant_id == tenant_id
    assert company.name == 'Factory'

@pytest.mark.asyncio
async def test_get_company_query_is_tenant_scoped():
    tenant_id = uuid4()
    principal = Principal(user_id=uuid4(), tenant_id=tenant_id)
    session = AsyncMock()
    result = MagicMock()
    result.scalar_one_or_none.return_value = None
    session.execute.return_value = result
    company = await get_company(session, principal, uuid4())
    assert company is None
    query = session.execute.call_args.args[0]
    assert 'companies.tenant_id' in str(query)

@pytest.mark.asyncio
async def test_list_companies_query_is_tenant_scoped():
    principal = Principal(user_id=uuid4(), tenant_id=uuid4())
    session = AsyncMock()
    result = MagicMock()
    result.scalars.return_value.all.return_value = []
    session.execute.return_value = result
    assert await list_companies(session, principal) == []
    assert 'companies.tenant_id' in str(session.execute.call_args.args[0])
