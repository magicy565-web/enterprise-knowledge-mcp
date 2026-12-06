"""Read verified company knowledge with a field-scoped upstream grant over stdio."""

import os
from urllib.parse import urlparse

import httpx
from mcp.server.fastmcp import FastMCP
from pydantic import BaseModel

server = FastMCP("enterprise-knowledge")


class ReviewedFact(BaseModel):
    field_id: str
    scope: dict[str, str]
    value: str | dict[str, str]
    verified_revision: int
    fact_id: str
    pack_version: str


class PublishedFacts(BaseModel):
    company_id: str
    facts: list[ReviewedFact]


@server.tool()
async def query_verified_knowledge(field_id: str | None = None) -> PublishedFacts:
    """Return current, reviewed facts within this connection's company and field grant."""
    base = os.environ["ENTERPRISE_KNOWLEDGE_API"].rstrip("/")
    parsed = urlparse(base)
    if parsed.scheme != "https" and not (
        parsed.scheme == "http" and parsed.hostname in {"127.0.0.1", "localhost", "::1"}
    ):
        raise ValueError("Use HTTPS or a loopback development API")
    async with httpx.AsyncClient(timeout=15, follow_redirects=False) as client:
        reply = await client.get(
            base + "/knowledge/published",
            headers={"Authorization": "Bearer " + os.environ["ENTERPRISE_KNOWLEDGE_TOKEN"]},
            params={"field_id": field_id} if field_id else {},
        )
        reply.raise_for_status()
        return PublishedFacts.model_validate(reply.json())


def main():
    server.run(transport="stdio")


if __name__ == "__main__":
    main()
