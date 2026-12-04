"""Small bol.com Retailer API v10 client: client-credentials token, cached, GET only."""
from __future__ import annotations

import base64
import os
import time
from typing import Any

import httpx

TOKEN_URL = "https://login.bol.com/token"
DEFAULT_BASE = "https://api.bol.com/retailer"
MEDIA = "application/vnd.retailer.v10+json"

# Buyer fields that never leave this process (they would otherwise go to the AI model).
PII_KEYS = {
    "salutation", "firstName", "surname", "streetName", "houseNumber",
    "houseNumberExtension", "extraAddressInformation", "zipCode", "email",
    "company", "deliveryPhoneNumber", "vatNumber", "kvkNumber", "pickupPointName",
    "customerDetails", "phoneNumber",
}


def strip_pii(obj: Any) -> Any:
    """Return a copy with buyer personal data removed (city and country are kept)."""
    if isinstance(obj, dict):
        return {k: strip_pii(v) for k, v in obj.items() if k not in PII_KEYS}
    if isinstance(obj, list):
        return [strip_pii(v) for v in obj]
    return obj


try:  # mcp >= 2 only shows the message of a ToolError to the client
    from mcp.server.mcpserver.exceptions import ToolError as _Base
except ImportError:  # mcp 1.x
    try:
        from mcp.server.fastmcp.exceptions import ToolError as _Base
    except ImportError:
        _Base = RuntimeError


class BolError(_Base):
    pass


class BolClient:
    def __init__(self, client_id: str | None = None, client_secret: str | None = None,
                 base_url: str | None = None, http: httpx.Client | None = None,
                 keep_pii: bool | None = None):
        self.client_id = client_id or os.environ.get("BOL_CLIENT_ID", "")
        self.client_secret = client_secret or os.environ.get("BOL_CLIENT_SECRET", "")
        self.base_url = (base_url or os.environ.get("BOL_BASE_URL") or DEFAULT_BASE).rstrip("/")
        self.token_url = os.environ.get("BOL_TOKEN_URL") or TOKEN_URL
        if keep_pii is None:
            keep_pii = os.environ.get("BOL_KEEP_PII", "") == "1"
        self.keep_pii = keep_pii
        self.http = http or httpx.Client(timeout=30)
        self._token: str | None = None
        self._token_exp = 0.0

    def _get_token(self) -> str:
        # bol asks not to fetch a token per request; reuse until 30 s before expiry.
        if self._token and time.time() < self._token_exp - 30:
            return self._token
        if not self.client_id or not self.client_secret:
            raise BolError("Set BOL_CLIENT_ID and BOL_CLIENT_SECRET (bol.com seller dashboard > Instellingen > Diensten > API Instellingen).")
        basic = base64.b64encode(f"{self.client_id}:{self.client_secret}".encode()).decode()
        r = self.http.post(self.token_url, data={"grant_type": "client_credentials"},
                           headers={"Authorization": f"Basic {basic}", "Accept": "application/json"})
        if r.status_code != 200:
            raise BolError(f"bol.com login failed ({r.status_code}): check the client id/secret.")
        body = r.json()
        self._token = body["access_token"]
        self._token_exp = time.time() + float(body.get("expires_in", 299))
        return self._token

    def get(self, path: str, params: dict[str, Any] | None = None) -> Any:
        clean = {k: (str(v).lower() if isinstance(v, bool) else v)
                 for k, v in (params or {}).items() if v is not None}
        for attempt in range(2):
            r = self.http.get(f"{self.base_url}{path}", params=clean,
                              headers={"Authorization": f"Bearer {self._get_token()}", "Accept": MEDIA})
            if r.status_code == 401 and attempt == 0:
                self._token = None  # expired early: one retry with a fresh token
                continue
            break
        if r.status_code == 429:
            raise BolError(f"bol.com rate limit hit; retry after {r.headers.get('Retry-After', '?')} s.")
        if r.status_code == 404:
            return {}
        if r.status_code >= 400:
            detail = r.text[:300]
            raise BolError(f"bol.com error {r.status_code}: {detail}")
        data = r.json() if r.content else {}
        return data if self.keep_pii else strip_pii(data)
