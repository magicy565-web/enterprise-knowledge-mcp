"""End-to-end synthetic acceptance via HTTP, the real worker and private parse artifacts."""

import hashlib
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import uuid4

import httpx
import jwt
import pytest
from sqlalchemy import create_engine
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.api.deps import get_db_session
from app.core.config import settings
from app.db.base import Base
from app.knowledge.standards import active_packs, identify
from app.main import app
from app.services.storage import get_storage
from app.workers import tasks

FIXTURES = Path(__file__).parent / "fixtures" / "manufacturing"
CASES = [
    ("footwear-runner", "RUN-01", "", "300", "360 pairs", "pairs"),
    ("footwear-sandal", "SAND-02", "", "48", "60 双", "pairs"),
    ("footwear-boot", "BOOT-03", "", "72", "84 pairs", "pairs"),
    ("stone-slab", "SLAB-01", "L-1", "20", "22 mm", "mm"),
    ("stone-tile", "TILE-02", "L-2", "18", "21 毫米", "mm"),
    ("stone-project", "PANEL-03", "L-3", "30", "32 mm", "mm"),
]


class MemoryBucket(dict):
    def ensure_bucket(self):
        pass

    def put_bytes(self, key, data, content_type):
        self[key] = data

    def get_bytes(self, key):
        return self[key]


def token(tenant, *, company=None, roles=(), actor_type=None, fields=None):
    now = datetime.now(UTC)
    claims = {
        "sub": str(uuid4()),
        "tenant_id": str(tenant),
        "iss": settings.jwt_issuer,
        "aud": settings.jwt_audience,
        "iat": now,
        "exp": now + timedelta(minutes=10),
        "roles": list(roles),
    }
    if company:
        claims["company_id"] = str(company)
    if actor_type:
        claims["actor_type"] = actor_type
    if fields is not None:
        claims.update(aud=settings.jwt_audience + "/knowledge", fields=fields)
    signed = jwt.encode(claims, settings.jwt_secret, algorithm=settings.jwt_algorithm)
    return {"Authorization": "Bearer " + signed}


@pytest.fixture
async def pilot(tmp_path, monkeypatch):
    path = (tmp_path / "companies.db").as_posix()
    sync = create_engine("sqlite:///" + path)
    engine = create_async_engine("sqlite+aiosqlite:///" + path)
    Base.metadata.create_all(sync)
    sessions = async_sessionmaker(engine, expire_on_commit=False)
    bucket = MemoryBucket()

    async def database():
        async with sessions() as session:
            yield session

    app.dependency_overrides[get_db_session] = database
    app.dependency_overrides[get_storage] = lambda: bucket
    monkeypatch.setattr(tasks, "sync_engine", sync)
    monkeypatch.setattr(tasks, "get_storage", lambda: bucket)
    # Deliver on the caller thread so no Redis daemon is required. The actual task runs.
    monkeypatch.setattr(tasks.process_source, "delay", tasks.process_source.run)
    try:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://pilot/api/v1"
        ) as client:
            yield client, bucket
    finally:
        app.dependency_overrides.clear()
        await engine.dispose()
        sync.dispose()


def test_industry_standards():
    packs = active_packs()
    assert set(packs) == {"common", "footwear", "stone"}
    for industry in ("footwear", "stone"):
        pack = packs[industry]
        assert 20 <= len(pack.fields) <= 30
        assert 10 <= len({f.question for f in pack.fields}) <= 20
        assert all(f.evidence and f.reviewer and f.refresh_on for f in pack.fields)
    assert identify(None, "sneaker factory cuts granite slab") is None
    assert identify("unlisted") is None
    thickness = next(f for f in packs["stone"].fields if f.field_id == "stone.thickness")
    assert thickness.parse("2 cm") == thickness.parse("20 毫米") == thickness.parse("20 mm")


@pytest.mark.parametrize("name,product,lot,initial,correction,unit", CASES)
async def test_factory_to_authorized_agent(
    pilot, monkeypatch, name, product, lot, initial, correction, unit
):
    client, bucket = pilot
    tenant = uuid4()
    operator = token(tenant)
    company = (await client.post("companies", headers=operator, json={"name": name})).json()["id"]
    other = (await client.post("companies", headers=operator, json={"name": "sibling"})).json()[
        "id"
    ]
    role, field, evidence = (
        ("quality", "stone.thickness", "dimension sheet")
        if lot
        else ("sales", "footwear.moq", "quotation")
    )
    employee = token(tenant, company=company, roles=[role], actor_type="employee")
    outsider = token(tenant, company=other, roles=[role], actor_type="employee")
    grant = token(tenant, company=company, fields=[field])
    base = f"companies/{company}/knowledge"
    scope = {"product": product}
    if lot:
        scope["lot"] = lot
    source_bytes = (FIXTURES / f"{name}.md").read_bytes()
    files = {"file": (name + ".md", source_bytes, "text/markdown")}
    upload = await client.post(f"companies/{company}/sources", headers=employee, files=files)
    assert upload.status_code == 202, upload.text
    source_id = upload.json()["id"]
    duplicate = await client.post(f"companies/{company}/sources", headers=employee, files=files)
    assert duplicate.status_code == 200 and duplicate.json()["id"] == source_id
    assert (await client.get(f"sources/{source_id}", headers=employee)).json()[
        "processing_status"
    ] == "parsed"
    assert (await client.get(f"sources/{source_id}/artifact", headers=outsider)).status_code == 404
    assert (await client.get(base + "/history", headers=token(uuid4()))).status_code == 404
    assert (await client.get(base + "/history", headers=grant)).status_code == 401

    history = (await client.get(base + "/history", headers=employee)).json()
    candidate = next(e for e in history["events"] if e["field_id"] == field)
    assert candidate["scope"] == scope
    assert candidate["body"]["value"] == {"amount": initial, "unit": unit}
    proof = candidate["body"]["evidence"]
    artifact = (
        await client.get(
            f"sources/{source_id}/artifact",
            params={"artifact_id": proof["artifact_id"]},
            headers=employee,
        )
    ).json()
    assert artifact["markdown"].splitlines()[proof["line"] - 1] == proof["quote"]
    assert proof["sha256"] == hashlib.sha256(source_bytes).hexdigest()
    assert (
        await client.post(f"sources/{source_id}/reprocess", headers=employee)
    ).status_code == 200
    new_artifact = (await client.get(f"sources/{source_id}/artifact", headers=employee)).json()
    assert new_artifact["id"] != artifact["id"]
    old_artifact = await client.get(
        f"sources/{source_id}/artifact",
        params={"artifact_id": proof["artifact_id"]},
        headers=employee,
    )
    assert old_artifact.json()["markdown"] == artifact["markdown"]
    assert source_bytes in bucket.values()
    assert (
        await client.get(f"sources/{source_id}/original", headers=employee)
    ).content == source_bytes
    assert (await client.get(f"sources/{source_id}/original", headers=outsider)).status_code == 404
    assert (await client.post(base + f"/extract/{source_id}", headers=employee)).json()[
        "revision"
    ] == history["revision"]
    assert (await client.get("knowledge/published", headers=grant)).json()["facts"] == []
    questions = (
        await client.get(base + "/interview", params={**scope, "limit": 100}, headers=employee)
    ).json()["questions"]
    assert any(q["status"] == "missing" and q["priority"] == "high" for q in questions)
    assert any(q["field_id"] == field and q["status"] == "unverified" for q in questions)

    def review(proposal, revision, evidence_type):
        return {
            "proposal": proposal,
            "expected_revision": revision,
            "decision": "approve",
            "evidence_type": evidence_type,
            "reason": "Checked the synthetic record and scope",
        }

    original_review = review(candidate["id"], history["revision"], evidence)
    invalid = token(tenant, company=company, roles=["other"], actor_type="employee")
    assert (
        await client.post(base + "/reviews", headers=invalid, json=original_review)
    ).status_code == 403
    assert (
        await client.post(base + "/reviews", headers=employee, json=original_review)
    ).status_code == 200
    retry = await client.post(base + "/reviews", headers=employee, json=original_review)
    assert retry.json()["revision"] == history["revision"] + 1
    facts = (await client.get("knowledge/published", headers=grant)).json()["facts"]
    assert len(facts) == 1 and facts[0]["value"]["amount"] == initial
    assert "evidence" not in facts[0] and "quote" not in facts[0]
    assert (
        await client.get(
            "knowledge/published", headers=token(tenant, company=other, fields=[field])
        )
    ).json()["facts"] == []
    assert (
        await client.get("knowledge/published", headers=token(tenant, company=company, fields=[]))
    ).json()["facts"] == []

    reply = {"field_id": field, "scope": scope, "answer": correction}
    answer = (await client.post(base + "/answers", headers=employee, json=reply)).json()
    assert answer["body"]["evidence"]["quote"] == correction
    assert (await client.get("knowledge/published", headers=grant)).json()["facts"] == []
    conflicts = (
        await client.get(
            base + "/interview", params={**scope, "status": "conflict"}, headers=employee
        )
    ).json()["questions"]
    assert [q["field_id"] for q in conflicts] == [field]
    latest = review(answer["id"], answer["revision"], "employee confirmation")
    stale = {**latest, "expected_revision": history["revision"]}
    assert (await client.post(base + "/reviews", headers=employee, json=stale)).status_code == 409
    assert (await client.post(base + "/reviews", headers=employee, json=latest)).status_code == 200
    corrected = (await client.get("knowledge/published", headers=grant)).json()["facts"]
    assert corrected[0]["value"]["amount"] == correction.split()[0]
    current = (await client.get(base + "/history", headers=employee)).json()
    assert current["revision"] == history["revision"] + 3
    assert current["events"][: len(history["events"])] == history["events"]
    later = datetime.now(UTC).date() + timedelta(days=366)
    monkeypatch.setattr("app.api.routes.knowledge.today_utc", lambda: later)
    assert (await client.get("knowledge/published", headers=grant)).json()["facts"] == []
    expired = await client.get(
        base + "/interview", params={**scope, "status": "expired"}, headers=employee
    )
    assert [q["field_id"] for q in expired.json()["questions"]] == [field]


async def test_missing_answer_reaches_a_real_stdio_agent(pilot):
    import asyncio
    import socket
    import sys

    import uvicorn
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    client, _ = pilot
    tenant = uuid4()
    company = (
        await client.post(
            "companies",
            headers=token(tenant),
            json={"name": "Synthetic interview", "industry": "footwear"},
        )
    ).json()["id"]
    employee = token(tenant, company=company, roles=["sales"], actor_type="employee")
    base = f"companies/{company}/knowledge"
    scope = {"product": "SIM-77", "color": "red"}
    field_id = "footwear.moq"
    questions = (
        await client.get(
            base + "/interview",
            headers=employee,
            params={**scope, "owner": "sales", "status": "missing"},
        )
    ).json()
    question = next(q for q in questions["questions"] if q["field_id"] == field_id)
    assert question["scope"] == scope and "colour" in question["question"]
    body = {"field_id": field_id, "scope": scope, "answer": "120 pairs"}
    answer = (await client.post(base + "/answers", headers=employee, json=body)).json()
    signed = token(tenant, company=company, fields=[field_id])["Authorization"].split()[1]

    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
        config = uvicorn.Config(app, log_level="error", lifespan="off")
        http_server = uvicorn.Server(config)
        serve = asyncio.create_task(http_server.serve(sockets=[sock]))
        try:
            async with asyncio.timeout(15):
                while not http_server.started:
                    await asyncio.sleep(0.05)
            params = StdioServerParameters(
                command=sys.executable,
                args=["-m", "app.knowledge.mcp_server"],
                env={
                    "ENTERPRISE_KNOWLEDGE_API": f"http://127.0.0.1:{port}/api/v1",
                    "ENTERPRISE_KNOWLEDGE_TOKEN": signed,
                },
            )
            async with stdio_client(params) as (read, write), ClientSession(read, write) as agent:
                await agent.initialize()
                assert [t.name for t in (await agent.list_tools()).tools] == [
                    "query_verified_knowledge"
                ]

                async def query(field):
                    reply = await agent.call_tool("query_verified_knowledge", {"field_id": field})
                    assert not reply.isError, reply.content
                    return reply.structuredContent["facts"]

                assert await query(field_id) == []
                review = {
                    "proposal": answer["id"],
                    "decision": "approve",
                    "expected_revision": answer["revision"],
                    "evidence_type": "employee confirmation",
                    "reason": "Simulated sales owner confirmed the red style",
                }
                assert (
                    await client.post(base + "/reviews", headers=employee, json=review)
                ).status_code == 200
                verified = await query(field_id)
                assert len(verified) == 1
                assert verified[0]["value"] == {"amount": "120", "unit": "pairs"}
                assert verified[0]["scope"] == scope
                assert await query("common.legal_name") == []
        finally:
            http_server.should_exit = True
            await serve


async def test_free_text_evidence_and_required_lab_report(pilot):
    client, _ = pilot
    tenant = uuid4()
    company = (
        await client.post(
            "companies",
            headers=token(tenant),
            json={"name": "Simulated lab report", "industry": "stone"},
        )
    ).json()["id"]
    employee = token(tenant, company=company, roles=["quality"], actor_type="employee")
    base = f"companies/{company}/knowledge"
    quote = "The measured water absorption for block A is 0.4%."
    files = {"file": ("report.md", quote.encode(), "text/markdown")}
    source = (
        await client.post(f"companies/{company}/sources", headers=employee, files=files)
    ).json()
    artifact = (await client.get(f"sources/{source['id']}/artifact", headers=employee)).json()
    scoped = {
        "field_id": "stone.absorption",
        "scope": {"product": "SIM", "lot": "A"},
        "answer": "0.4%",
    }
    claim = {
        **scoped,
        "source_id": source["id"],
        "artifact_id": artifact["id"],
        "line": 1,
        "quote": quote,
    }
    assert (
        await client.post(base + "/candidates", headers=employee, json={**claim, "answer": "0.3%"})
    ).status_code == 422
    assert (
        await client.post(
            base + "/candidates", headers=employee, json={**claim, "artifact_id": str(uuid4())}
        )
    ).status_code == 404
    interview = (await client.post(base + "/answers", headers=employee, json=scoped)).json()
    review = {
        "proposal": interview["id"],
        "expected_revision": interview["revision"],
        "decision": "approve",
        "reason": "Checked by simulated quality lead",
        "evidence_type": "employee confirmation",
    }
    assert (await client.post(base + "/reviews", headers=employee, json=review)).status_code == 422
    assert (
        await client.post(
            base + "/reviews", headers=employee, json={**review, "evidence_type": "lab report"}
        )
    ).status_code == 422
    candidate = (await client.post(base + "/candidates", headers=employee, json=claim)).json()
    valid = {
        **review,
        "proposal": candidate["id"],
        "expected_revision": candidate["revision"],
        "evidence_type": "lab report",
    }
    assert (await client.post(base + "/reviews", headers=employee, json=valid)).status_code == 200
    grant = token(tenant, company=company, fields=[scoped["field_id"]])
    result = (await client.get("knowledge/published", headers=grant)).json()["facts"]
    assert result[0]["value"] == {"amount": "0.4", "unit": "%"}


async def test_registration_recognizes_category_and_preserves_declared_markets(pilot):
    client, _ = pilot
    tenant = uuid4()
    operator = token(tenant)
    company = (
        await client.post(
            "companies",
            headers=operator,
            json={
                "name": "Synthetic registration",
                "product": "S1",
                "product_category": "sneaker",
                "application": "running",
                "export_markets": ["DE", "NL"],
            },
        )
    ).json()
    assert company["industry"] == "footwear"
    base = f"companies/{company['id']}/knowledge"
    data = (await client.get(base + "/history", headers=operator)).json()
    assert data["revision"] == 3
    assert {e["kind"] for e in data["events"]} == {"propose"}
    market = next(e for e in data["events"] if e["field_id"] == "common.markets")
    assert market["body"]["evidence"]["submitted_value"] == ["DE", "NL"]
    grant = token(tenant, company=company["id"], fields=["common.markets"])
    assert (await client.get("knowledge/published", headers=grant)).json()["facts"] == []


MEDIA_CASES = [
    ("quotation.pdf", "footwear", "240"),
    ("quotation.docx", "footwear", "240"),
    ("specification.xlsx", "stone", "20"),
    ("quotation.png", "footwear", "240"),
    ("interview-en.wav", "stone", "floor"),
]


@pytest.mark.parametrize("filename,industry,expected", MEDIA_CASES)
async def test_live_media(pilot, filename, industry, expected):
    """Opt in with RUN_DOCLING_MEDIA=1 and DOCLING_SERVE_URL pointing to a real parser."""
    import mimetypes
    import os

    if os.environ.get("RUN_DOCLING_MEDIA") != "1":
        pytest.skip("Live Docling service required")
    client, _ = pilot
    tenant = uuid4()
    company = (
        await client.post(
            "companies",
            headers=token(tenant),
            json={"name": "Synthetic media", "industry": industry},
        )
    ).json()["id"]
    employee = token(tenant, company=company, roles=["quality"], actor_type="employee")
    raw = (FIXTURES / "media" / filename).read_bytes()
    mime = mimetypes.guess_type(filename)[0] or "application/octet-stream"
    response = await client.post(
        f"companies/{company}/sources", headers=employee, files={"file": (filename, raw, mime)}
    )
    assert response.status_code == 202, response.text
    source_id = response.json()["id"]
    response = await client.get(f"sources/{source_id}/artifact", headers=employee)
    assert response.status_code == 200, response.text
    artifact = response.json()
    assert artifact["parser_name"] == "docling" and expected in artifact["markdown"].casefold()
    assert (await client.get(f"sources/{source_id}/original", headers=employee)).content == raw
    history = (await client.get(f"companies/{company}/knowledge/history", headers=employee)).json()
    field = (
        "common.application"
        if filename.endswith(".wav")
        else "stone.thickness"
        if industry == "stone"
        else "footwear.moq"
    )
    claim = next(e for e in history["events"] if e["field_id"] == field)
    proof = claim["body"]["evidence"]
    assert proof["artifact_id"] == artifact["id"]
    assert proof["quote"] == artifact["markdown"].splitlines()[proof["line"] - 1]
