"""The MCP tool server gives the same answers as the direct calls, so the cloud app scores
listings exactly like the notebooks. The server runs in this process on a free local port."""

import socket
import threading
import time
from dataclasses import asdict

import pytest
import uvicorn

from src.agents.consumer import make_ranking_node
from src.agents.merchant import make_evaluating_node
from src.schemas import ParsedQuery
from src.tools.landed_cost import compute_landed_cost
from src.tools.risk import assess, match_flags


@pytest.fixture(scope="module")
def server():
    from cloud import mcp_server

    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    config = uvicorn.Config(mcp_server.mcp.streamable_http_app(), host="127.0.0.1", port=port,
                            log_level="warning", lifespan="on")  # fmt: skip
    srv = uvicorn.Server(config)
    thread = threading.Thread(target=srv.run, daemon=True)
    thread.start()
    for _ in range(100):
        if srv.started:
            break
        time.sleep(0.05)
    yield mcp_server, f"http://127.0.0.1:{port}/mcp"
    srv.should_exit = True
    thread.join(timeout=5)


@pytest.fixture
def remote(server, cfg, data, monkeypatch):
    """The server, on the same config and sample data as the test."""
    mod, url = server
    monkeypatch.setattr(mod, "cfg", cfg)
    monkeypatch.setattr(mod, "data", data)
    monkeypatch.setattr(mod, "FLAGS", {f.id: f for f in data.red_flags})
    monkeypatch.setattr(mod.index, "cfg", cfg["rag"])
    monkeypatch.setenv("MCP_URL", url)
    return mod


def test_risk_scores_match_for_every_sample_listing(remote, cfg, data):
    from cloud.tools_client import assess_all

    listings = data.listings
    direct = [asdict(assess(x, data.prices, data.red_flags, cfg)) for x in listings]
    assert [asdict(r) for r in assess_all(listings)] == direct

    # confirmed flags replace the keyword matches, as after the Merchant's reflection
    flag = data.red_flags[0]
    confirmed = {listings[0].listing_id: [flag], listings[1].listing_id: []}
    want = [asdict(assess(x, data.prices, data.red_flags, cfg, confirmed[x.listing_id]))
            for x in listings[:2]]  # fmt: skip
    assert [asdict(r) for r in assess_all(listings[:2], confirmed)] == want


def test_landed_costs_and_red_flags_match(remote, cfg, data):
    from cloud.tools_client import RemoteIndex, landed_costs

    p = cfg["pricing"]
    want = [compute_landed_cost(x.price, x.shipping, x.delivery_type,
                                float(p["default_shipping_estimate"]), float(p["default_tax_rate"]))
            for x in data.listings]  # fmt: skip
    assert landed_costs(data.listings) == want

    scam = next(x for x in data.listings if match_flags(x.raw_description, data.red_flags))
    ids = [f.id for f in match_flags(scam.raw_description, data.red_flags)]
    got = RemoteIndex().retrieve(scam.raw_description, ids)
    assert [f.id for f in got] == ids[: cfg["rag"]["top_k"]]


def test_agents_give_the_same_result_over_mcp(remote, cfg, data, llm, monkeypatch):
    state = {"parsed_query": ParsedQuery(card_name="Charizard", budget=500),
             "candidate_listings": data.listings}  # fmt: skip
    over_mcp = make_evaluating_node(data, cfg, llm)(state)
    ranked_mcp = make_ranking_node(cfg)({**state, **over_mcp})
    monkeypatch.delenv("MCP_URL")
    direct = make_evaluating_node(data, cfg, llm)(state)
    ranked = make_ranking_node(cfg)({**state, **direct})
    assert over_mcp["evaluated_listings"] == direct["evaluated_listings"]
    pick = lambda r: [x.listing.listing_id for x in r.get("ranked_listings") or []]
    assert pick(ranked_mcp) == pick(ranked)


def test_no_mcp_url_means_no_network(cfg, data, llm, monkeypatch):
    monkeypatch.delenv("MCP_URL", raising=False)
    import cloud.tools_client as tc

    monkeypatch.setattr(tc, "call_tool", lambda *a, **k: pytest.fail("called the MCP server"))
    state = {"parsed_query": ParsedQuery(card_name="Pikachu"), "candidate_listings": data.listings}
    assert make_evaluating_node(data, cfg, llm)(state)["evaluated_listings"]
