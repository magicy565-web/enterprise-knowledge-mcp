from __future__ import annotations

import hashlib
import json
from datetime import UTC, date, datetime, timedelta
from itertools import groupby
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.knowledge.extraction import answer_scope, extract, field_scope
from app.knowledge.standards import Pack, StandardField, fields_for, identify, load_pack
from app.models.company import Company
from app.models.knowledge import KnowledgeEvent
from app.models.source import ParseArtifact, Source


class StaleReview(ValueError):
    pass


def canonical(value: object) -> str:
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


class Ledger:
    def __init__(self, db: Session, tenant_id: UUID, company_id: UUID, *, write: bool = False):
        query = select(Company).where(Company.id == company_id, Company.tenant_id == tenant_id)
        self.company = db.scalar(query.with_for_update() if write else query)
        if self.company is None:
            raise LookupError("Company not found")
        self.db = db
        self.events = list(
            db.scalars(
                select(KnowledgeEvent)
                .where(
                    KnowledgeEvent.company_id == company_id, KnowledgeEvent.tenant_id == tenant_id
                )
                .order_by(KnowledgeEvent.revision)
            )
        )
        self.by_key = {e.dedup_key: e for e in self.events}

    @property
    def revision(self) -> int:
        return self.events[-1].revision if self.events else 0

    def append(
        self, kind: str, field_id: str, version: str, scope: dict, body: dict, actor: UUID | None
    ) -> KnowledgeEvent:
        key = self.key(kind, field_id, version, scope, body, actor)
        if key in self.by_key:
            return self.by_key[key]
        event = KnowledgeEvent(
            tenant_id=self.company.tenant_id,
            company_id=self.company.id,
            revision=self.revision + 1,
            kind=kind,
            field_id=field_id,
            pack_version=version,
            scope=scope,
            body=body,
            dedup_key=key,
            actor_id=actor,
        )
        self.db.add(event)
        self.db.flush()
        self.events.append(event)
        self.by_key[key] = event
        return event

    @staticmethod
    def key(kind, field_id, version, scope, body, actor):
        proof = body.get("evidence", {})
        if kind == "propose" and actor is None and proof.get("kind") == "document":
            # A second parse of the same original can reproduce an already reviewed claim.
            body = {**body, "evidence": {k: v for k, v in proof.items() if k != "artifact_id"}}
        return hashlib.sha256(
            canonical([kind, field_id, version, scope, body, str(actor)]).encode()
        ).hexdigest()

    def pack(self) -> Pack:
        pack = identify(self.company.industry)
        if pack is None:
            raise ValueError("Select a supported industry before collecting knowledge")
        return pack

    def field(self, field_id: str) -> tuple[StandardField, str]:
        field = fields_for(self.pack()).get(field_id)
        if field is None:
            raise ValueError("Unknown field for this company's knowledge pack")
        return field

    def ingest(self, source: Source, artifact: ParseArtifact, markdown: str) -> None:
        if (source.tenant_id, source.company_id, artifact.tenant_id, artifact.source_id) != (
            self.company.tenant_id,
            self.company.id,
            self.company.tenant_id,
            source.id,
        ):
            raise LookupError("Source or artifact not found")
        pack = identify(self.company.industry, markdown)
        if pack is None:
            return
        if not self.company.industry:
            self.company.industry = pack.id
        fields = fields_for(pack)
        for field, scope, value, line, quote in extract(pack, markdown):
            self.append(
                "propose",
                field.field_id,
                fields[field.field_id][1],
                scope,
                {
                    "value": value,
                    "evidence": {
                        "kind": "document",
                        "source_id": str(source.id),
                        "artifact_id": str(artifact.id),
                        "sha256": source.sha256,
                        "line": line,
                        "quote": quote,
                    },
                },
                None,
            )

    def answer(self, field_id: str, scope: dict, answer: str, actor: UUID):
        field, version = self.field(field_id)
        return self.append(
            "propose",
            field_id,
            version,
            answer_scope(field, scope),
            {
                "value": field.parse(answer),
                "evidence": {
                    "kind": "interview",
                    "quote": answer,
                    "respondent": str(actor),
                    "question": field.question,
                },
            },
            actor,
        )

    def decide(
        self,
        target: UUID,
        decision: str,
        expected: int,
        reason: str,
        actor: UUID,
        roles: tuple[str, ...],
        evidence_type: str,
    ):
        proposal = next((e for e in self.events if e.id == target and e.kind == "propose"), None)
        if proposal is None:
            raise LookupError("Proposal not found")
        pack = load_pack(proposal.field_id.split(".")[0], proposal.pack_version)
        field = next(f for f in pack.fields if f.field_id == proposal.field_id)
        if field.reviewer not in roles:
            raise PermissionError(f"Review requires the {field.reviewer} role")
        if decision == "approve":
            if evidence_type not in field.evidence:
                raise ValueError("Choose an evidence type allowed by the field standard")
            if (
                proposal.body["evidence"]["kind"] in {"interview", "registration"}
                and evidence_type != "employee confirmation"
            ):
                raise ValueError("A company declaration requires employee confirmation")
        body = {
            "proposal": str(target),
            "reason": reason,
            "expected_revision": expected,
            "role": field.reviewer,
            "review_days": field.review_days,
            "evidence_type": evidence_type,
        }
        key = self.key(decision, field.field_id, proposal.pack_version, proposal.scope, body, actor)
        if key in self.by_key:
            return self.by_key[key]
        if expected != self.revision:
            raise StaleReview("Knowledge changed; read the current revision and review again")
        return self.append(
            decision, field.field_id, proposal.pack_version, proposal.scope, body, actor
        )

    def groups(self):
        def key(event):
            return event.field_id, canonical(event.scope)

        return {k: list(v) for k, v in groupby(sorted(self.events, key=key), key)}

    def gaps(self, scope: dict, today: date, role: str | None = None):
        groups = self.groups()
        result = []
        for field, _ in fields_for(self.pack()).values():
            if role and field.reviewer != role:
                continue
            subject = field_scope(field, scope)
            events = groups.get((field.field_id, canonical(subject)), [])
            status, _ = resolve(events, today)
            if status != "verified":
                result.append(
                    {
                        "field_id": field.field_id,
                        "status": status,
                        "scope": subject,
                        "priority": field.priority,
                        "owner": field.reviewer,
                        "question": field.question,
                        "question_zh": field.question_zh,
                        "evidence": field.evidence,
                    }
                )
        return sorted(
            result,
            key=lambda g: (g["priority"] != "high", g["status"] != "conflict", g["field_id"]),
        )

    def published(self, allowed: set[str], today: date):
        results = []
        for (field_id, _), events in self.groups().items():
            if field_id not in allowed:
                continue
            status, fact = resolve(events, today)
            if status == "verified":
                proposal, decision = fact
                results.append(
                    {
                        "field_id": field_id,
                        "scope": proposal.scope,
                        "value": proposal.body["value"],
                        "verified_revision": decision.revision,
                        "fact_id": str(proposal.id),
                        "pack_version": proposal.pack_version,
                    }
                )
        return results


def resolve(events: list[KnowledgeEvent], today: date):
    proposals = {}
    pending = set()
    approved = None
    decision = None
    for event in events:
        if event.kind == "propose":
            ident = str(event.id)
            proposals[ident] = event
            pending.add(ident)
        elif event.kind == "approve":
            approved = event.body["proposal"]
            decision = event
            pending.clear()
        elif event.kind == "reject":
            target = event.body["proposal"]
            pending.discard(target)
            if target == approved:
                approved = None
                decision = None
    active = pending | ({approved} if approved else set())
    if len({canonical(proposals[k].body["value"]) for k in active}) > 1:
        return "conflict", None
    if approved and decision:
        expires = decision.created_at.date() + timedelta(days=decision.body["review_days"])
        if today >= expires:
            return "expired", None
        return "verified", (proposals[approved], decision)
    return ("unverified" if pending else "missing"), None


def today_utc() -> date:
    return datetime.now(UTC).date()
