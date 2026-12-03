"""End to end: start the real `bol-seller-mcp` process over stdio, talk to it with a real MCP
client, against a fake bol.com (token + Retailer API) on localhost. Checks login, the tool call,
the v10 media type, and that buyer personal data never reaches the client."""
import asyncio
import json
import os
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

SEEN = []

ORDER = {"orders": [{"orderId": "A1", "orderPlacedDateTime": "2026-12-01T10:00:00+01:00",
                     "shipmentDetails": {"firstName": "Jan", "surname": "Jansen", "email": "jan@x.nl",
                                         "streetName": "Kerkstraat", "zipCode": "1000AA",
                                         "city": "Amsterdam", "countryCode": "NL"},
                     "orderItems": [{"ean": "8712345678901", "quantity": 2, "unitPrice": 24.99}]}]}


class FakeBol(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, code, body):
        raw = json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_POST(self):
        SEEN.append(("POST", self.path, self.headers.get("Authorization", "")))
        self._send(200, {"access_token": "tok", "expires_in": 299})

    def do_GET(self):
        SEEN.append(("GET", self.path, self.headers.get("Accept", "")))
        if self.headers.get("Authorization") != "Bearer tok":
            return self._send(401, {})
        self._send(200, ORDER)


def _serve():
    srv = HTTPServer(("127.0.0.1", 0), FakeBol)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def _env(port):
    return {**os.environ, "BOL_CLIENT_ID": "id", "BOL_CLIENT_SECRET": "secret",
            "BOL_TOKEN_URL": f"http://127.0.0.1:{port}/token",
            "BOL_BASE_URL": f"http://127.0.0.1:{port}/retailer"}


def test_stdio_server_against_fake_bol():
    srv = _serve()
    params = StdioServerParameters(command=sys.executable, args=["-m", "bol_mcp.server"],
                                   env=_env(srv.server_port))

    async def run():
        async with stdio_client(params) as (r, w):
            async with ClientSession(r, w) as s:
                await s.initialize()
                tools = {t.name for t in (await s.list_tools()).tools}
                res = await s.call_tool("list_orders", {"status": "OPEN"})
                return tools, res

    tools, res = asyncio.run(run())
    srv.shutdown()
    assert len(tools) == 12
    text = json.dumps([c.model_dump() for c in res.content]) + json.dumps(getattr(res, "structured_content", None) or getattr(res, "structuredContent", None) or {})
    assert "8712345678901" in text and "Amsterdam" in text
    for pii in ("Jansen", "jan@x.nl", "Kerkstraat", "1000AA"):
        assert pii not in text, pii
    assert SEEN[0][0] == "POST" and SEEN[0][2].startswith("Basic ")
    get = next(x for x in SEEN if x[0] == "GET")
    assert get[1].startswith("/retailer/orders?") and get[2] == "application/vnd.retailer.v10+json"


def test_check_command():
    srv = _serve()
    out = subprocess.run([sys.executable, "-m", "bol_mcp.server", "--check"], env=_env(srv.server_port),
                         capture_output=True, text=True, timeout=30)
    srv.shutdown()
    assert out.returncode == 0 and "OK" in out.stdout and "1 open order" in out.stdout


def test_check_without_credentials_fails_cleanly():
    env = {k: v for k, v in os.environ.items() if not k.startswith("BOL_")}
    out = subprocess.run([sys.executable, "-m", "bol_mcp.server", "--check"], env=env,
                         capture_output=True, text=True, timeout=30)
    assert out.returncode == 1 and "BOL_CLIENT_ID" in out.stdout
