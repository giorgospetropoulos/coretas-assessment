"""Frankfurter API client: European Central Bank reference rates, no API key needed.

HTTP only. Any failure is raised as FxUnavailableError so callers can fall back.
"""

from datetime import date
from decimal import Decimal

import httpx


class FxUnavailableError(RuntimeError):
    """Rates could not be fetched or the response was not usable."""


class FrankfurterClient:
    def __init__(
        self,
        base_url: str,
        timeout: float = 5.0,
        transport: httpx.BaseTransport | None = None,
    ):
        self._base_url = base_url.rstrip("/")
        self._timeout = timeout
        self._transport = transport  # tests inject httpx.MockTransport

    def fetch_usd_eur_rates(self, start: date, end: date) -> dict[date, Decimal]:
        """USD->EUR rate for every working day in [start, end] that the ECB published."""
        url = f"{self._base_url}/{start.isoformat()}..{end.isoformat()}"
        try:
            with httpx.Client(
                timeout=self._timeout, transport=self._transport, follow_redirects=True
            ) as client:
                response = client.get(url, params={"base": "USD", "symbols": "EUR"})
                response.raise_for_status()
                # parse_float=Decimal: keep the published rates exact.
                payload = response.json(parse_float=Decimal)
        except (httpx.HTTPError, ValueError) as exc:
            raise FxUnavailableError(f"Could not fetch rates from {url}: {exc}") from exc

        try:
            rates = {
                date.fromisoformat(day): Decimal(values["EUR"])
                for day, values in payload["rates"].items()
            }
        except (KeyError, TypeError, ValueError, AttributeError) as exc:
            raise FxUnavailableError(f"Unexpected response from {url}: {exc!r}") from exc

        if any(rate <= 0 for rate in rates.values()):
            raise FxUnavailableError(f"Non-positive rate in response from {url}")
        return rates
