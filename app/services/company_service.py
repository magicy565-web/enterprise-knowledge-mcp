from uuid import UUID
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.security import Principal
from app.models.company import Company
from app.schemas.company import CompanyCreate

async def create_company(session: AsyncSession, principal: Principal, payload: CompanyCreate) -> Company:
    company = Company(tenant_id=principal.tenant_id, name=payload.name.strip(), industry=payload.industry, country=payload.country.upper() if payload.country else None, website=str(payload.website) if payload.website else None)
    session.add(company)
    await session.commit()
    await session.refresh(company)
    return company

async def get_company(session: AsyncSession, principal: Principal, company_id: UUID) -> Company | None:
    result = await session.execute(select(Company).where(Company.id == company_id, Company.tenant_id == principal.tenant_id))
    return result.scalar_one_or_none()

async def list_companies(session: AsyncSession, principal: Principal) -> list[Company]:
    result = await session.execute(select(Company).where(Company.tenant_id == principal.tenant_id).order_by(Company.created_at.desc()))
    return list(result.scalars().all())
