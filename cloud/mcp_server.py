"""MCP server for the pricing and scam tools: `python -m cloud.mcp_server`.

It wraps the functions the agents already call directly (src/tools, the Merchant's Chroma
red-flag index), so the scores don't change. On Cloud Run it is a private service: only the
web app's service account can call it (the web app signs each call, cloud/tools_client.py).
"""

import os
from dataclasses import asdict
from typing import Any

from mcp.server.fastmcp import FastMCP

from src.agents.merchant import RedFlagIndex
from src.config import load_config
from src.pipeline import load_data
from src.schemas import CardListing
from src.tools.landed_cost import compute_landed_cost
from src.tools.prices import condition_adjusted, find_printing, pick_variant_price
from src.tools.risk import assess, match_flags

cfg = load_config()
data = load_data(cfg)
index = RedFlagIndex(data.red_flags, cfg)
FLAGS = {f.id: f for f in data.red_flags}

mcp = FastMCP(
    "card-tools",
    host=os.getenv("MCP_HOST", "0.0.0.0"),
    port=int(os.getenv("PORT", "8080")),
    stateless_http=True,
    json_response=True,
)


@mcp.tool()
def market_price(
    card_name: str, set_hint: str | None = None, condition: str = "NM"
) -> dict[str, Any]:
    """Market price of a card (TCGplayer, via TCGdex), and the same price for its condition."""
    entry = find_printing(data.prices, card_name, set_hint)
    price = pick_variant_price(entry.get("variants", {}), None) if entry else None
    if price is None:
        return {"found": False}
    return {
        "found": True,
        "name": entry.get("name"),
        "market": price,
        "for_condition": condition_adjusted(price, condition, cfg, set_hint),
    }


@mcp.tool()
def landed_costs(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Total cost of each listing: price, shipping and tax. Each item has `price` and,
    optionally, `shipping` and `delivery_type`."""
    p = cfg["pricing"]
    return [
        compute_landed_cost(
            price=float(x["price"]),
            shipping=x.get("shipping"),
            delivery_type=x.get("delivery_type") or "unknown",
            default_shipping_estimate=float(p["default_shipping_estimate"]),
            tax_rate=float(p["default_tax_rate"]),
        ).model_dump()
        for x in items
    ]


@mcp.tool()
def assess_listings(
    listings: list[CardListing], confirmed: dict[str, list[str]] | None = None
) -> list[dict[str, Any]]:
    """Scam-risk score and decision (ok, warn, reject) for a batch of listings. `confirmed`:
    for each listing id, the red-flag ids the Merchant's reflection confirmed; they replace
    the keyword matches for that listing."""
    out = []
    for x in listings:
        ids = (confirmed or {}).get(x.listing_id)
        kept = None if ids is None else [FLAGS[i] for i in ids if i in FLAGS]
        out.append(asdict(assess(x, data.prices, data.red_flags, cfg, kept)))
    return out


@mcp.tool()
def search_red_flags(text: str, keyword_ids: list[str] | None = None) -> list[dict[str, Any]]:
    """The scam guide's closest entries for a listing's text (Chroma retrieval)."""
    if keyword_ids is None:
        keyword_ids = [f.id for f in match_flags(text, data.red_flags)]
    return [asdict(f) for f in index.retrieve(text, keyword_ids)]


if __name__ == "__main__":
    mcp.run(transport="streamable-http")
