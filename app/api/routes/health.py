from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession
from app.api.deps import get_db_session

router = APIRouter(tags=['health'])

@router.get('/health/live')
async def live():
    return {'status': 'alive'}

@router.get('/health/ready')
async def ready(session: AsyncSession = Depends(get_db_session)):
    try:
        await session.execute(text('SELECT 1'))
    except Exception as exc:
        raise HTTPException(status_code=503, detail='database unavailable') from exc
    return {'status': 'ready'}
