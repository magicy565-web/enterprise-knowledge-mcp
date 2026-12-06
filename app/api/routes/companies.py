from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from app.api.deps import get_current_principal, get_db_session
from app.core.security import Principal
from app.schemas.company import CompanyCreate, CompanyRead
from app.services.company_service import create_company, get_company, list_companies

router = APIRouter(prefix='/companies', tags=['companies'])

@router.post('', response_model=CompanyRead, status_code=status.HTTP_201_CREATED)
async def create(payload: CompanyCreate, principal: Principal = Depends(get_current_principal), session: AsyncSession = Depends(get_db_session)):
    if principal.company_id:
        raise HTTPException(status_code=403, detail="Tenant-level identity required")
    return await create_company(session, principal, payload)

@router.get('', response_model=list[CompanyRead])
async def list_all(principal: Principal = Depends(get_current_principal), session: AsyncSession = Depends(get_db_session)):
    return await list_companies(session, principal)

@router.get('/{company_id}', response_model=CompanyRead)
async def read(company_id: UUID, principal: Principal = Depends(get_current_principal), session: AsyncSession = Depends(get_db_session)):
    company = await get_company(session, principal, company_id)
    if company is None:
        raise HTTPException(status_code=404, detail='company not found')
    return company
