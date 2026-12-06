"""Exercise the two real MCP tools using an isolated, synthetic shoe-factory interview."""

import argparse
import asyncio
import json
import os
import secrets
import socket
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import uuid4

import httpx
import jwt
import uvicorn
from preview import FIELD, call, read_binding, run, session


async def demo(site_server, output, projects):
    output.mkdir(parents=True, exist_ok=False)
    workspaces = output / "workspaces"
    workspaces.mkdir()
    # Keep the pilot database and signer local to this run.
    os.environ.update(
        APP_ENV="test",
        DATABASE_URL="sqlite+aiosqlite:///" + (output / "pilot.sqlite").resolve().as_posix(),
        JWT_SECRET=secrets.token_hex(32),
    )
    from app.core.config import settings
    from app.db.base import Base
    from app.db.session import engine
    from app.main import app

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    tenant, employee = uuid4(), uuid4()

    def auth(company=None, grant=False):
        now = datetime.now(UTC)
        claims = {
            "sub": str(employee),
            "tenant_id": str(tenant),
            "iat": now,
            "exp": now + timedelta(minutes=15),
            "iss": settings.jwt_issuer,
            "aud": settings.jwt_audience,
        }
        if company:
            claims.update(company_id=company, actor_type="employee", roles=["sales"])
        if grant:
            claims.update(aud=settings.jwt_audience + "/knowledge", fields=[FIELD])
        return jwt.encode(claims, settings.jwt_secret, algorithm=settings.jwt_algorithm)

    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        url = f"http://127.0.0.1:{sock.getsockname()[1]}/api/v1"
        api = uvicorn.Server(uvicorn.Config(app, log_level="error", lifespan="off"))
        serving = asyncio.create_task(api.serve(sockets=[sock]))
        try:
            async with asyncio.timeout(20):
                while not api.started:
                    await asyncio.sleep(0.05)
            async with httpx.AsyncClient(base_url=url, trust_env=False) as http:

                async def post(path, body, token):
                    response = await http.post(
                        path, json=body, headers={"Authorization": "Bearer " + token}
                    )
                    response.raise_for_status()
                    return response.json()

                company = (
                    await post("companies", {"name": "模拟鞋厂", "industry": "footwear"}, auth())
                )["id"]
                staff = auth(company)
                prefix = f"companies/{company}/knowledge"
                answer = await post(
                    prefix + "/answers",
                    {
                        "field_id": FIELD,
                        "scope": {"product": "SIM-77", "color": "red"},
                        "answer": "120 pairs",
                    },
                    staff,
                )
                os.environ["ENTERPRISE_KNOWLEDGE_API"] = url
                os.environ["ENTERPRISE_KNOWLEDGE_TOKEN"] = auth(company, grant=True)
                private_env = {
                    k: os.environ[k]
                    for k in ("ENTERPRISE_KNOWLEDGE_API", "ENTERPRISE_KNOWLEDGE_TOKEN")
                }
                async with session(
                    sys.executable, ["-m", "app.knowledge.mcp_server"], private_env
                ) as knowledge:
                    before = await call(knowledge, "query_verified_knowledge", field_id=FIELD)
                    if before["facts"]:
                        raise RuntimeError("Unreviewed MOQ unexpectedly available")
                await post(
                    prefix + "/reviews",
                    {
                        "proposal": answer["id"],
                        "decision": "approve",
                        "expected_revision": answer["revision"],
                        "evidence_type": "employee confirmation",
                        "reason": "模拟销售负责人确认 SIM-77 红色款 120 双起订",
                    },
                    staff,
                )
            async with session(
                "node",
                [str(site_server.resolve())],
                {
                    "MAUS_SITE_PROJECTS": str(projects.resolve()),
                    "MAUS_SITE_BOT_WORKSPACES": str(workspaces.resolve()),
                },
            ) as site:
                state = await call(site, "createProject", name="SIM-77 红色款采购预览")
            bindings = output / "binding.json"
            bindings.write_text(
                json.dumps(
                    {
                        "company_id": company,
                        "project_id": state["id"],
                        "product": "SIM-77",
                        "color": "red",
                        "factory": "模拟鞋厂",
                        "field_id": FIELD,
                    },
                    ensure_ascii=False,
                    indent=2,
                ),
                encoding="utf-8",
            )
            result = await run(read_binding(bindings), site_server, workspaces, projects)
            (output / "result.json").write_text(
                json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"
            )
            print(json.dumps(result, ensure_ascii=False))
        finally:
            api.should_exit = True
            await serving
            await engine.dispose()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--site-server", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path, help="New private run directory")
    parser.add_argument("--projects", required=True, type=Path, help="site-agent project store")
    args = parser.parse_args()
    asyncio.run(demo(args.site_server, args.output.resolve(), args.projects))
