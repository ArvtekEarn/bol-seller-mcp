# bol-seller-mcp

<!-- mcp-name: io.github.ArvtekEarn/bol-seller-mcp -->

Ask Claude (or any MCP client) about **your own bol.com seller account**: orders, returns, LVB/FBB stock,
buy-box share, search-term volumes, rankings, performance scores and commission.

**Read-only and privacy-first.** It can't change an order, offer, price or stock, because it only sends GET requests.
Buyer names, addresses, e-mails, phone numbers and VAT/KvK numbers are removed *before* anything reaches the AI
model. City and country are kept. It runs on your own computer with your own API key, and nothing goes to a third party.

> Unofficial. Not affiliated with or endorsed by bol.com. Uses the official Retailer API v10 only.

## What you can ask

- "Which returns are still open, and what reasons do buyers give?"
- "Did I lose the buy box on offer 1234 this month? Who is cheaper?"
- "How often is 'koffiemok' searched on bol, and what related terms are rising?"
- "What would bol's commission be if I sell EAN 8712345678901 at €24.99?"
- "How is my returns score this week compared with bol's norm?"
- "Which LVB products have fewer than 10 units left?"

## Tools (12, all read-only)

| Tool | What it reads |
|---|---|
| `list_orders`, `get_order` | Orders (FBR/FBB), items, prices, delivery city/country |
| `list_shipments` | Shipments, filter by order |
| `list_returns` | Returns and reasons, handled or open |
| `get_inventory` | LVB/FBB stock at bol |
| `get_offer` | Your offer: price, stock, why it isn't published |
| `offer_insights` | Visits or buy-box % over time, NL/BE |
| `competing_offers` | All sellers on an EAN, who holds the buy box |
| `search_term_volume` | Search volume on bol.com, related terms |
| `product_ranks` | Search/browse rank of an EAN on a date |
| `performance_indicator` | Your seller score vs bol's norm for a week |
| `commission` | bol's commission for an EAN at a price |

## Setup (5 minutes)

1. **API credentials:** bol.com seller dashboard → *Instellingen* → *Diensten* → *API Instellingen* → create credentials
   (client id + secret). Read-only use is enough.
2. **Install:** `pip install bol-seller-mcp` (or use `uvx bol-seller-mcp`, no install needed).
3. **Test the connection (no AI involved):**
   ```sh
   BOL_CLIENT_ID=... BOL_CLIENT_SECRET=... bol-seller-mcp --check
   ```
   It prints `OK: logged in to bol.com, N open order(s)` or a clear error.
4. **Add it to Claude Desktop** (`claude_desktop_config.json`):
   ```json
   {
     "mcpServers": {
       "bol": {
         "command": "uvx",
         "args": ["bol-seller-mcp"],
         "env": {"BOL_CLIENT_ID": "...", "BOL_CLIENT_SECRET": "..."}
       }
     }
   }
   ```
   Claude Code: `claude mcp add bol -e BOL_CLIENT_ID=... -e BOL_CLIENT_SECRET=... -- uvx bol-seller-mcp`

### Options

| Variable | Default | Effect |
|---|---|---|
| `BOL_KEEP_PII` | off | `1` keeps buyer personal data in results (not recommended) |
| `BOL_BASE_URL` | `https://api.bol.com/retailer` | Override the API base URL (testing) |

## Nederlands, kort

Stel Claude vragen over je eigen bol.com-verkopersaccount: bestellingen, retouren, LVB-voorraad, buy box,
zoekvolumes en commissie. **Alleen lezen**: er kan niets worden gewijzigd. Namen, adressen, e-mails en
telefoonnummers van klanten worden verwijderd vóór de AI ze ziet. Draait op je eigen computer met je eigen
API-sleutel. Installatie: zie *Setup* hierboven.

## Development

```sh
pip install -e .[test]
pytest -q
```
The tests check every tool against bol's v10 OpenAPI paths and parameters, and run the real server over stdio
against a fake bol.com to verify login, token reuse, and that buyer data never reaches the client. CI covers
mcp 1.x and 2.x on Python 3.10–3.13.

Issues and requests are welcome. If you'd like scheduled reports (a weekly buy-box / returns digest) or a hosted
version, say so in an issue.

## Licence

MIT
