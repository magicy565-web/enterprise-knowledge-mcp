from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest

from app.core.security import Principal
from app.services.source_service import get_source, latest_artifact, list_company_sources


@pytest.mark.asyncio
async def test_get_source_query_is_tenant_scoped():
    principal = Principal(user_id=uuid4(), tenant_id=uuid4())
    session = AsyncMock()
    result = MagicMock()
    result.scalar_one_or_none.return_value = None
    session.execute.return_value = result

    assert await get_source(session, principal, uuid4()) is None
    statement = session.execute.call_args.args[0]
    assert "sources.tenant_id" in str(statement)


@pytest.mark.asyncio
async def test_list_company_sources_query_is_tenant_scoped():
    principal = Principal(user_id=uuid4(), tenant_id=uuid4())
    session = AsyncMock()
    result = MagicMock()
    result.scalars.return_value.all.return_value = []
    session.execute.return_value = result

    assert await list_company_sources(session, principal, uuid4()) == []
    statement = session.execute.call_args.args[0]
    assert "sources.tenant_id" in str(statement)
    assert "sources.company_id" in str(statement)


@pytest.mark.asyncio
async def test_latest_artifact_query_is_tenant_scoped():
    principal = Principal(user_id=uuid4(), tenant_id=uuid4())
    session = AsyncMock()
    result = MagicMock()
    result.scalar_one_or_none.return_value = None
    session.execute.return_value = result

    assert await latest_artifact(session, principal, uuid4()) is None
    statement = session.execute.call_args.args[0]
    assert "parse_artifacts.tenant_id" in str(statement)
