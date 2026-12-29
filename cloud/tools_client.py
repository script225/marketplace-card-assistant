"""The agents' side of the MCP tools: plain (synchronous) functions that call
cloud/mcp_server.py when MCP_URL is set. The Merchant and the Consumer import this only then;
without MCP_URL they call src/tools directly, so the notebooks and tests run offline.

On Cloud Run each call carries a Google identity token for the MCP service (service-to-service
authentication); against http://localhost no token is needed.
"""

import asyncio
import os
from typing import Any

import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

from src.schemas import CardListing, LandedCostResult
from src.tools.risk import RedFlag, RiskResult


def url() -> str:
    return os.getenv("MCP_URL", "http://localhost:8081/mcp")


def _headers() -> dict[str, str]:
    u = url()
    if u.startswith(("http://localhost", "http://127.0.0.1")):
        return {}
    import google.auth.transport.requests
    import google.oauth2.id_token

    token = google.oauth2.id_token.fetch_id_token(
        google.auth.transport.requests.Request(), u.removesuffix("/mcp")
    )
    return {"Authorization": f"Bearer {token}"}


async def _call(name: str, args: dict[str, Any]) -> Any:
    async with (
        httpx.AsyncClient(headers=_headers(), timeout=30, follow_redirects=True) as http,
        streamable_http_client(url(), http_client=http) as (read, write, _),
        ClientSession(read, write) as session,
    ):
        await session.initialize()
        result = await session.call_tool(name, args)
    if result.isError:
        raise RuntimeError(result.content[0].text if result.content else f"{name} failed")
    out = result.structuredContent or {}
    return out["result"] if set(out) == {"result"} else out


def call_tool(name: str, **args: Any) -> Any:
    """One MCP tool call, from ordinary code (each call opens and closes its own session)."""
    return asyncio.run(_call(name, args))


def assess_all(
    listings: list[CardListing], confirmed: dict[str, list[RedFlag]] | None = None
) -> list[RiskResult]:
    """Risk results for a batch of listings, in one round trip."""
    if not listings:
        return []
    ids = None if confirmed is None else {k: [f.id for f in v] for k, v in confirmed.items()}
    rows = call_tool("assess_listings", listings=[x.model_dump(mode="json") for x in listings],
                     confirmed=ids)  # fmt: skip
    return [RiskResult(**r) for r in rows]


def landed_costs(listings: list[CardListing]) -> list[LandedCostResult]:
    """Landed cost for a batch of listings, in one round trip."""
    if not listings:
        return []
    items = [{"price": x.price, "shipping": x.shipping, "delivery_type": x.delivery_type}
             for x in listings]  # fmt: skip
    return [LandedCostResult(**r) for r in call_tool("landed_costs", items=items)]


class RemoteIndex:
    """Stands in for the Merchant's RedFlagIndex when the MCP server holds the Chroma index."""

    def retrieve(self, text: str, keyword_ids: list[str]) -> list[RedFlag]:
        rows = call_tool("search_red_flags", text=text, keyword_ids=keyword_ids)
        return [RedFlag(**r) for r in rows]


__all__ = ["RemoteIndex", "assess_all", "call_tool", "landed_costs"]
