import httpx
import pytest
import respx

from bol_mcp.client import BolClient, BolError, MEDIA, TOKEN_URL, strip_pii

BASE = "https://api.bol.com/retailer"


def mk(**kw):
    return BolClient("id", "secret", http=httpx.Client(), **kw)


def token_route(mock, n=[0]):
    return mock.post(TOKEN_URL).mock(return_value=httpx.Response(
        200, json={"access_token": "tok", "token_type": "Bearer", "expires_in": 299}))


ORDER = {
    "orderId": "A2K8290LP8",
    "shipmentDetails": {"firstName": "Jan", "surname": "Peeters", "streetName": "Kerkstraat",
                        "houseNumber": "1", "zipCode": "1000", "city": "Brussel",
                        "countryCode": "BE", "email": "x@y.be", "deliveryPhoneNumber": "0470"},
    "billingDetails": {"firstName": "Jan", "vatNumber": "BE0123", "city": "Brussel"},
    "orderItems": [{"orderItemId": "1", "quantity": 2, "unitPrice": 19.99,
                    "product": {"ean": "8712345678901", "title": "Mok"}}],
}


@respx.mock
def test_token_reused_and_headers():
    tok = token_route(respx)
    route = respx.get(f"{BASE}/orders").mock(return_value=httpx.Response(200, json={"orders": []}))
    c = mk()
    c.get("/orders", {"status": "OPEN", "page": 1, "x": None})
    c.get("/orders", {"status": "OPEN"})
    assert tok.call_count == 1
    req = route.calls[0].request
    assert req.headers["Accept"] == MEDIA
    assert req.headers["Authorization"] == "Bearer tok"
    assert "x=" not in str(req.url) and "status=OPEN" in str(req.url)
    assert tok.calls[0].request.headers["Authorization"].startswith("Basic ")
    assert b"grant_type=client_credentials" in tok.calls[0].request.content


@respx.mock
def test_pii_removed_by_default():
    token_route(respx)
    respx.get(f"{BASE}/orders/A2K8290LP8").mock(return_value=httpx.Response(200, json=ORDER))
    out = mk().get("/orders/A2K8290LP8")
    sd = out["shipmentDetails"]
    assert sd == {"city": "Brussel", "countryCode": "BE"}
    assert "vatNumber" not in out["billingDetails"]
    assert out["orderItems"][0]["unitPrice"] == 19.99


@respx.mock
def test_keep_pii_opt_in():
    token_route(respx)
    respx.get(f"{BASE}/orders/A").mock(return_value=httpx.Response(200, json=ORDER))
    assert mk(keep_pii=True).get("/orders/A")["shipmentDetails"]["surname"] == "Peeters"


@respx.mock
def test_bool_params_lowercase():
    token_route(respx)
    route = respx.get(f"{BASE}/returns").mock(return_value=httpx.Response(200, json={}))
    mk().get("/returns", {"handled": False})
    assert "handled=false" in str(route.calls[0].request.url)


@respx.mock
def test_401_retries_once_with_new_token():
    tok = token_route(respx)
    route = respx.get(f"{BASE}/inventory").mock(side_effect=[
        httpx.Response(401), httpx.Response(200, json={"inventory": []})])
    assert mk().get("/inventory") == {"inventory": []}
    assert tok.call_count == 2 and route.call_count == 2


@respx.mock
def test_errors():
    token_route(respx)
    respx.get(f"{BASE}/a").mock(return_value=httpx.Response(429, headers={"Retry-After": "5"}))
    respx.get(f"{BASE}/b").mock(return_value=httpx.Response(400, text="bad ean"))
    respx.get(f"{BASE}/c").mock(return_value=httpx.Response(404))
    c = mk()
    with pytest.raises(BolError, match="retry after 5"):
        c.get("/a")
    with pytest.raises(BolError, match="400"):
        c.get("/b")
    assert c.get("/c") == {}


def test_missing_credentials(monkeypatch):
    monkeypatch.delenv("BOL_CLIENT_ID", raising=False)
    monkeypatch.delenv("BOL_CLIENT_SECRET", raising=False)
    with pytest.raises(BolError, match="BOL_CLIENT_ID"):
        BolClient(http=httpx.Client()).get("/orders")


@respx.mock
def test_bad_login():
    respx.post(TOKEN_URL).mock(return_value=httpx.Response(401))
    with pytest.raises(BolError, match="login failed"):
        mk().get("/orders")


def test_strip_pii_nested_lists():
    assert strip_pii([{"a": [{"email": "e", "ean": "1"}]}]) == [{"a": [{"ean": "1"}]}]
