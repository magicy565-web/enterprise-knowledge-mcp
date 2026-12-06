from uuid import UUID
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.security import Principal
from app.knowledge.ledger import Ledger
from app.knowledge.standards import active_packs, identify
from app.models.company import Company
from app.schemas.company import CompanyCreate

async def create_company(session: AsyncSession, principal: Principal, payload: CompanyCreate) -> Company:
    company = Company(tenant_id=principal.tenant_id, name=payload.name.strip(), industry=payload.industry, country=payload.country.upper() if payload.country else None, website=str(payload.website) if payload.website else None)
    session.add(company)
    if payload.product_category or payload.application or payload.export_markets:
        inferred = identify(payload.industry, payload.product_category or "")
        if inferred and not company.industry:
            company.industry = inferred.id
        await session.flush()

        def declarations(db):
            ledger = Ledger(db, principal.tenant_id, company.id, write=True)
            version = active_packs()["common"].version
            scope = {"product": payload.product} if payload.product else {}
            for field_id, value, subject in (
                ("common.category", payload.product_category, scope),
                ("common.application", payload.application, scope),
                ("common.markets", ", ".join(payload.export_markets), {}),
            ):
                if value:
                    ledger.append("propose", field_id, version, subject, {
                        "value": value,
                        "evidence": {"kind": "registration", "quote": value,
                                     "submitted_value": payload.export_markets
                                     if field_id == "common.markets" else value,
                                     "respondent": str(principal.user_id)},
                    }, principal.user_id)
        await session.run_sync(declarations)
    await session.commit()
    await session.refresh(company)
    return company

async def get_company(session: AsyncSession, principal: Principal, company_id: UUID) -> Company | None:
    if principal.company_id and principal.company_id != company_id:
        return None
    result = await session.execute(select(Company).where(Company.id == company_id, Company.tenant_id == principal.tenant_id))
    return result.scalar_one_or_none()

async def list_companies(session: AsyncSession, principal: Principal) -> list[Company]:
    query = select(Company).where(Company.tenant_id == principal.tenant_id)
    if principal.company_id:
        query = query.where(Company.id == principal.company_id)
    result = await session.execute(query.order_by(Company.created_at.desc()))
    return list(result.scalars().all())
