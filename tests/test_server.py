"""Every tool maps to a real GET path of the official v10 spec, with the right query names."""
import asyncio
import json
from pathlib import Path

import httpx
import respx

from bol_mcp import server
from bol_mcp.client import BolClient, TOKEN_URL

SPEC = Path(__file__).parent / "retailer-v10-get-paths.json"

CALLS = {
    "list_orders": {"status": "ALL", "change_interval_minute": 60},
    "get_order": {"order_id": "A1"},
    "list_shipments": {"order_id": "A1"},
    "list_returns": {"handled": False},
    "get_inventory": {"query": "8712345678901"},
    "get_offer": {"offer_id": "O1"},
    "offer_insights": {"offer_id": "O1", "metric": "BUY_BOX_PERCENTAGE"},
    "search_term_volume": {"search_term": "koffiemok"},
    "product_ranks": {"ean": "1", "date": "2026-12-01", "type": "SEARCH"},
    "performance_indicator": {"name": "RETURNS", "year": 2026, "week": 48},
    "competing_offers": {"ean": "1", "country_code": "BE"},
    "commission": {"ean": "1", "unit_price": 19.99},
}


def _matches(template, path):
    a, b = template.split("/"), path.split("/")
    return len(a) == len(b) and all(x == y or x.startswith("{") for x, y in zip(a, b))


@respx.mock
def test_every_tool_hits_a_spec_path_with_spec_params():
    spec = json.loads(SPEC.read_text())
    respx.post(TOKEN_URL).mock(return_value=httpx.Response(200, json={"access_token": "t", "expires_in": 299}))
    route = respx.get(url__startswith="https://api.bol.com/retailer/").mock(
        return_value=httpx.Response(200, json={"ok": True}))
    server._client = BolClient("id", "s", http=httpx.Client())
    tools = asyncio.run(server.mcp.list_tools())
    assert {t.name for t in tools} == set(CALLS)
    for name, args in CALLS.items():
        n = route.call_count
        asyncio.run(server.mcp.call_tool(name, args))
        assert route.call_count == n + 1, name
        url = route.calls[-1].request.url
        path = "/retailer" + url.path.split("/retailer", 1)[1]
        tmpl = next((t for t in spec if _matches(t, path)), None)
        assert tmpl, f"{name}: {path} not in spec"
        assert set(url.params.keys()) <= set(spec[tmpl]), f"{name}: {set(url.params)} vs {spec[tmpl]}"
