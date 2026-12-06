from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import JSON, DateTime, ForeignKey, Integer, String, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.source import utc_now


class KnowledgeEvent(Base):
    """One immutable proposal or human decision in the company's revision log."""

    __tablename__ = "knowledge_events"
    __table_args__ = (
        UniqueConstraint("tenant_id", "company_id", "revision", name="uq_knowledge_revision"),
        UniqueConstraint("company_id", "dedup_key", name="uq_knowledge_dedup"),
    )
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    tenant_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    company_id: Mapped[UUID] = mapped_column(ForeignKey("companies.id", ondelete="CASCADE"))
    revision: Mapped[int] = mapped_column(Integer)
    kind: Mapped[str] = mapped_column(String(16))
    field_id: Mapped[str] = mapped_column(String(100))
    pack_version: Mapped[str] = mapped_column(String(32))
    scope: Mapped[dict] = mapped_column(JSON)
    body: Mapped[dict] = mapped_column(JSON)
    dedup_key: Mapped[str] = mapped_column(String(64))
    actor_id: Mapped[UUID | None] = mapped_column(Uuid)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
