"""Build a local procurement preview using the knowledge and site-agent stdio tools."""

import argparse
import asyncio
import hashlib
import json
import os
import re
import sys
from contextlib import asynccontextmanager
from html import escape
from pathlib import Path
from string import Template
from uuid import UUID, uuid4

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import get_default_environment, stdio_client

FIELD = "footwear.moq"
TEMPLATE = Path(__file__).with_name("product.html")


@asynccontextmanager
async def session(command, args, env):
    params = StdioServerParameters(command=command, args=args, env=env)
    async with stdio_client(params) as (reader, writer), ClientSession(reader, writer) as client:
        await client.initialize()
        yield client


async def call(client, tool, **arguments):
    reply = await client.call_tool(tool, arguments)
    if reply.isError or not isinstance(reply.structuredContent, dict):
        raise RuntimeError(f"{tool} failed to return a structured result")
    return reply.structuredContent


def select_fact(result, company, product):
    if result.get("company_id") != company or not isinstance(result.get("facts"), list):
        raise ValueError("Knowledge response does not match the bound company")
    scope = {"product": product, "color": "red"}
    matches = [f for f in result["facts"] if f["field_id"] == FIELD and f["scope"] == scope]
    if not matches:
        return None
    if len(matches) != 1:
        raise ValueError("Multiple MOQ facts match the same variant")
    fact = matches[0]
    value = fact["value"]
    if (
        not isinstance(value, dict)
        or value.get("unit") != "pairs"
        or not re.fullmatch(r"[1-9][0-9]*", str(value.get("amount", "")))
    ):
        raise ValueError("Expected a positive whole-pair MOQ")
    if type(fact["verified_revision"]) is not int or fact["verified_revision"] < 1:
        raise ValueError("Expected a verified revision")
    return {
        "field_id": FIELD,
        "scope": scope,
        "amount": str(value["amount"]),
        "unit": "pairs",
        "fact_id": str(UUID(fact["fact_id"])),
        "verified_revision": fact["verified_revision"],
        "pack_version": fact["pack_version"],
    }


def render(factory, product, fact):
    terms = "红色款起订量待确认" if fact is None else f"红色款 {fact['amount']} 双起订"
    return Template(TEMPLATE.read_text(encoding="utf-8")).substitute(
        factory=escape(factory), product=escape(product, quote=True), color="红色", terms=terms
    )


def read_binding(path):
    data = json.loads(path.read_text(encoding="utf-8"))
    if set(data) != {"company_id", "project_id", "factory", "field_id", "product", "color"}:
        raise ValueError("Supply exactly the site, company, display name, field, model and color")
    for key in ("company_id", "project_id"):
        data[key] = str(UUID(data[key]))
    if data.get("field_id") != FIELD or data.get("color") != "red":
        raise ValueError("This pilot accepts a site-authorized red footwear MOQ only")
    for key in ("product", "factory"):
        if not isinstance(data.get(key), str) or not 0 < len(data[key].strip()) <= 160:
            raise ValueError(f"Invalid site binding: {key}")
    return {
        k: data[k] for k in ("company_id", "project_id", "factory", "field_id", "product", "color")
    }


async def prepare(site, knowledge, binding, workspace_root):
    project = binding["project_id"]
    state = await call(site, "getProject", projectId=project)
    workspace = workspace_root / project
    workspace.mkdir(parents=True, exist_ok=True)
    bound = workspace / "procurement-binding.json"
    existing = state.get("importedSource")
    if existing and (existing.get("threadId") != project or not bound.is_file()):
        raise ValueError("Choose a dedicated procurement preview project")
    if state.get("sites", {}).get("remoteProjectId"):
        raise ValueError("Choose a local-only procurement project")
    if not existing and (state.get("preview") or any(state.get("stages", {}).values())):
        raise ValueError("Choose an empty local preview project")
    result = await call(knowledge, "query_verified_knowledge", field_id=FIELD)
    fact = select_fact(result, binding["company_id"], binding["product"])
    try:
        with bound.open("x", encoding="utf-8") as handle:
            json.dump(binding, handle, ensure_ascii=False)
    except FileExistsError:
        if json.loads(bound.read_text(encoding="utf-8")) != binding:
            raise ValueError("Existing preview belongs to a different site binding") from None

    page = render(binding["factory"], binding["product"], fact).encode()
    digest = hashlib.sha256(page).hexdigest()
    # Import only this newly generated public directory. Audit data stays one level above it.
    attempt = workspace / str(uuid4())
    public = attempt / "public"
    public.mkdir(parents=True)
    (public / "index.html").write_bytes(page)
    receipt = {
        "project_id": project,
        "company_id": binding["company_id"],
        "fact": fact,
        "page_sha256": digest,
        "field_id": FIELD,
        "scope": {"product": binding["product"], "color": binding["color"]},
    }
    private = attempt / "evidence.json"
    private.write_text(json.dumps(receipt, ensure_ascii=False, indent=2), encoding="utf-8")
    imported = await call(
        site,
        "importSiteSource",
        projectId=project,
        expectedRevision=state["revision"],
        threadId=project,
        directory=f"{attempt.name}/public",
    )
    preview = await call(
        site, "buildPreview", projectId=project, expectedRevision=imported["revision"]
    )
    if not preview.get("previewUrl"):
        raise RuntimeError("site-agent did not start its local preview listener")
    receipt.update(preview_revision=preview["previewRevision"], source_hash=preview["sourceHash"])
    private.write_text(json.dumps(receipt, ensure_ascii=False, indent=2), encoding="utf-8")
    return {
        "preview_url": preview["previewUrl"],
        "preview_revision": preview["previewRevision"],
        "private_evidence": str(private),
    }


async def run(binding, site_server, workspace_root, projects_dir=None):
    workspace_root = workspace_root.resolve()
    site_env = {"MAUS_SITE_BOT_WORKSPACES": str(workspace_root)}
    if projects_dir:
        site_env["MAUS_SITE_PROJECTS"] = str(projects_dir.resolve())
    knowledge_env = {
        k: os.environ[k] for k in ("ENTERPRISE_KNOWLEDGE_API", "ENTERPRISE_KNOWLEDGE_TOKEN")
    }
    async with (
        session(sys.executable, ["-m", "app.knowledge.mcp_server"], knowledge_env) as knowledge,
        session("node", [str(site_server.resolve())], site_env) as site,
    ):
        result = await prepare(site, knowledge, binding, workspace_root)
    receipt = json.loads(Path(result["private_evidence"]).read_text(encoding="utf-8"))
    process = await asyncio.create_subprocess_exec(
        "node",
        str(Path(__file__).with_name("open-preview.mjs")),
        str(site_server.resolve()),
        binding["project_id"],
        str(result["preview_revision"]),
        receipt["source_hash"],
        env={**get_default_environment(), **site_env},
        stdout=asyncio.subprocess.PIPE,
    )
    stdout, _ = await process.communicate()
    if process.returncode:
        raise RuntimeError("Could not reopen the local site-agent preview")
    result["preview_url"] = stdout.decode().strip()
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binding", type=Path, required=True)
    parser.add_argument("--site-server", type=Path, required=True)
    parser.add_argument("--workspaces", type=Path, required=True)
    parser.add_argument("--projects", type=Path)
    args = parser.parse_args()
    result = asyncio.run(
        run(read_binding(args.binding), args.site_server, args.workspaces, args.projects)
    )
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
