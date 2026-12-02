"""Frankfurter client against a mocked HTTP transport: no network."""

from datetime import date
from decimal import Decimal

import httpx
import pytest

from app.integrations.frankfurter_client import FrankfurterClient, FxUnavailableError

BASE_URL = "https://api.frankfurter.dev/v1"

# Shaped like a real response (USD->EUR, 2026-11-20 is a Friday, the weekend is missing).
PAYLOAD = """{"amount": 1.0, "base": "USD", "start_date": "2026-11-20", "end_date": "2026-11-23",
"rates": {"2026-11-20": {"EUR": 0.90992}, "2026-11-23": {"EUR": 0.91416}}}"""


def client_returning(handler) -> FrankfurterClient:
    return FrankfurterClient(BASE_URL, transport=httpx.MockTransport(handler))


def test_parses_rates_exactly_as_decimals():
    requests = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(200, text=PAYLOAD, headers={"content-type": "application/json"})

    rates = client_returning(handler).fetch_usd_eur_rates(date(2026, 11, 20), date(2026, 11, 23))

    assert rates == {
        date(2026, 11, 20): Decimal("0.90992"),
        date(2026, 11, 23): Decimal("0.91416"),
    }
    assert str(requests[0].url) == f"{BASE_URL}/2026-11-20..2026-11-23?base=USD&symbols=EUR"


@pytest.mark.parametrize(
    "response",
    [
        httpx.Response(500, text="server error"),
        httpx.Response(200, text="not json"),
        httpx.Response(200, json={"unexpected": "shape"}),
        httpx.Response(200, json={"rates": {"2026-11-20": {"USD": 1.1}}}),
        httpx.Response(200, json={"rates": {"not-a-date": {"EUR": 0.9}}}),
        httpx.Response(200, json={"rates": {"2026-11-20": {"EUR": 0}}}),
    ],
)
def test_unusable_response_raises_fx_unavailable(response):
    with pytest.raises(FxUnavailableError):
        client_returning(lambda request: response).fetch_usd_eur_rates(
            date(2026, 11, 20), date(2026, 11, 23)
        )


def test_network_error_raises_fx_unavailable():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("connection refused", request=request)

    with pytest.raises(FxUnavailableError):
        client_returning(handler).fetch_usd_eur_rates(date(2026, 11, 20), date(2026, 11, 23))
