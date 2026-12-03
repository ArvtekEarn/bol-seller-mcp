"""MCP tools. All read-only: nothing here can change an order, offer, price or stock."""
from __future__ import annotations

from typing import Literal

try:  # mcp >= 2
    from mcp.server.mcpserver import MCPServer as _Server
except ImportError:  # mcp 1.x
    from mcp.server.fastmcp import FastMCP as _Server

from .client import BolClient

mcp = _Server(
    "bol-seller",
    instructions=(
        "Read-only access to the user's own bol.com seller account (Retailer API v10): orders, "
        "shipments, returns, LVB/FBB stock, offers, offer visits and buy-box share, search-term "
        "volumes, rankings, performance indicators and commission. Buyer names, addresses, e-mails "
        "and phone numbers are removed before results reach you. Amounts are in EUR."
    ),
)

_client: BolClient | None = None


def client() -> BolClient:
    global _client
    if _client is None:
        _client = BolClient()
    return _client


Period = Literal["DAY", "WEEK", "MONTH"]


@mcp.tool()
def list_orders(status: Literal["OPEN", "SHIPPED", "ALL"] = "OPEN",
                fulfilment_method: Literal["FBR", "FBB", "ALL"] = "ALL",
                page: int = 1, change_interval_minute: int | None = None) -> dict:
    """List orders (50 per page). FBR = shipped by the seller, FBB = by bol (LVB)."""
    return client().get("/orders", {"status": status, "fulfilment-method": fulfilment_method,
                                     "page": page, "change-interval-minute": change_interval_minute})


@mcp.tool()
def get_order(order_id: str) -> dict:
    """One order with items, prices and delivery city/country (no buyer identity)."""
    return client().get(f"/orders/{order_id}")


@mcp.tool()
def list_shipments(page: int = 1, fulfilment_method: Literal["FBR", "FBB"] | None = None,
                   order_id: str | None = None) -> dict:
    """List shipments, newest first; filter by order id."""
    return client().get("/shipments", {"page": page, "fulfilment-method": fulfilment_method,
                                        "order-id": order_id})


@mcp.tool()
def list_returns(handled: bool = False, fulfilment_method: Literal["FBR", "FBB"] | None = None,
                 page: int = 1) -> dict:
    """List returns with reasons. handled=False shows returns still waiting for the seller."""
    return client().get("/returns", {"handled": handled, "fulfilment-method": fulfilment_method,
                                      "page": page})


@mcp.tool()
def get_inventory(page: int = 1, query: str | None = None, quantity: str | None = None) -> dict:
    """LVB/FBB stock held by bol. query = EAN or title text; quantity = range like '0-10'."""
    return client().get("/inventory", {"page": page, "query": query, "quantity": quantity})


@mcp.tool()
def get_offer(offer_id: str) -> dict:
    """One of the seller's offers: price, stock, fulfilment, condition, notPublishableReasons."""
    return client().get(f"/offers/{offer_id}")


@mcp.tool()
def offer_insights(offer_id: str, metric: Literal["PRODUCT_VISITS", "BUY_BOX_PERCENTAGE"],
                   period: Period = "WEEK", number_of_periods: int = 8) -> dict:
    """Visits or buy-box share for an offer over time, per country (NL/BE)."""
    return client().get("/insights/offer", {"offer-id": offer_id, "name": metric, "period": period,
                                             "number-of-periods": number_of_periods})


@mcp.tool()
def search_term_volume(search_term: str, period: Period = "MONTH", number_of_periods: int = 6,
                       related_search_terms: bool = True) -> dict:
    """How often a term is searched on bol.com, with related terms."""
    return client().get("/insights/search-terms", {
        "search-term": search_term, "period": period, "number-of-periods": number_of_periods,
        "related-search-terms": related_search_terms})


@mcp.tool()
def product_ranks(ean: str, date: str, type: Literal["SEARCH", "BROWSE"] | None = None,
                  page: int = 1) -> dict:
    """Where a product ranked in search or browse on a date (YYYY-MM-DD)."""
    return client().get("/insights/product-ranks", {"ean": ean, "date": date, "type": type,
                                                     "page": page})


@mcp.tool()
def performance_indicator(name: Literal["CANCELLATIONS", "FULFILMENT", "PHONE_AVAILABILITY",
                                        "RESPONSE_TIME", "CASE_ITEM_RATIO", "TRACK_AND_TRACE",
                                        "RETURNS", "REVIEWS"],
                          year: int, week: int) -> dict:
    """Seller score vs bol's norm for one ISO week."""
    return client().get("/insights/performance/indicator",
                        {"name": name, "year": str(year), "week": str(week)})


@mcp.tool()
def competing_offers(ean: str, country_code: Literal["NL", "BE"] | None = None,
                     best_offer_only: bool = False, page: int = 1) -> dict:
    """All sellers' offers on a product (price, condition, fulfilment): who holds the buy box."""
    return client().get(f"/products/{ean}/offers", {"country-code": country_code,
                                                     "best-offer-only": best_offer_only, "page": page})


@mcp.tool()
def commission(ean: str, unit_price: float,
               condition: Literal["NEW", "AS_NEW", "GOOD", "REASONABLE", "MODERATE"] = "NEW") -> dict:
    """bol's commission for selling this EAN at this price (fixed + percentage, total)."""
    return client().get(f"/commission/{ean}", {"unit-price": unit_price, "condition": condition})


def check() -> int:
    """`bol-seller-mcp --check`: log in and read one page of open orders, without the AI."""
    from .client import BolError
    try:
        data = client().get("/orders", {"status": "OPEN", "page": 1})
    except BolError as e:
        print(f"FAILED: {e}")
        return 1
    print(f"OK: logged in to bol.com, {len(data.get('orders', []))} open order(s) on page 1.")
    return 0


def main() -> None:
    import sys
    if "--check" in sys.argv[1:]:
        raise SystemExit(check())
    if "--version" in sys.argv[1:]:
        from . import __version__
        print(__version__)
        return
    mcp.run()


if __name__ == "__main__":
    main()
