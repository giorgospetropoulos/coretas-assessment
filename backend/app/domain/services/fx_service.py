"""Currency conversion with daily USD/EUR rates held in memory.

Rates are loaded once at startup (see `load_fx_service`) for every calendar day, so a lookup
is a plain dict access. Money stays in integer cents: a conversion rounds once, to whole cents.
"""

import logging
from collections.abc import Mapping
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Literal, Protocol

from app.integrations.frankfurter_client import FxUnavailableError

FxSource = Literal["ecb", "fallback"]
SUPPORTED_CURRENCIES = frozenset({"EUR", "USD"})

# Fetch a week before the first day, so a range starting on a weekend or holiday still has
# the previous working day's rate.
LOOKBACK = timedelta(days=7)

logger = logging.getLogger(__name__)


class FxError(ValueError):
    """A conversion that can't be done (e.g. an unsupported currency)."""


class RateSource(Protocol):
    def fetch_usd_eur_rates(self, start: date, end: date) -> dict[date, Decimal]: ...


class FxService:
    def __init__(self, rates: Mapping[date, Decimal], source: FxSource):
        if not rates:
            raise ValueError("FxService needs at least one rate")
        self._rates = dict(rates)
        self._first = min(self._rates)
        self._last = max(self._rates)
        self.source: FxSource = source

    def rate_usd_eur(self, day: date) -> Decimal:
        """Rate for a day; days outside the loaded range use the nearest loaded day."""
        if day in self._rates:
            return self._rates[day]
        return self._rates[self._first] if day < self._first else self._rates[self._last]

    def convert_cents(self, cents: int, from_currency: str, to_currency: str, day: date) -> int:
        for currency in (from_currency, to_currency):
            if currency not in SUPPORTED_CURRENCIES:
                raise FxError(f"Unsupported currency {currency!r}")
        if from_currency == to_currency:
            return cents

        rate = self.rate_usd_eur(day)
        if from_currency == "USD":
            amount = Decimal(cents) * rate
        else:
            amount = Decimal(cents) / rate
        return int(amount.quantize(Decimal(1), rounding=ROUND_HALF_UP))


def load_fx_service(
    rate_source: RateSource,
    start: date,
    end: date,
    fallback_rate: Decimal,
) -> FxService:
    """Build the FxService for every day in [start, end]; use the fallback rate on failure."""
    if start > end:
        raise ValueError(f"start {start} is after end {end}")

    try:
        fetched = rate_source.fetch_usd_eur_rates(start - LOOKBACK, end)
        if not fetched:
            raise FxUnavailableError("no rates returned")
    except FxUnavailableError as exc:
        logger.warning(
            "FX rates unavailable (%s); using fallback USD->EUR rate %s for every day",
            exc,
            fallback_rate,
        )
        return FxService(_constant(fallback_rate, start, end), source="fallback")

    rates = _forward_fill(fetched, start, end)
    logger.info("FX rates loaded from ECB: %d days (%s..%s)", len(rates), start, end)
    return FxService(rates, source="ecb")


def _forward_fill(published: Mapping[date, Decimal], start: date, end: date) -> dict[date, Decimal]:
    """One rate per calendar day: days without a published rate use the previous one."""
    ordered = sorted(published.items())
    filled: dict[date, Decimal] = {}
    index = 0
    latest: Decimal | None = None
    for day in _days(start, end):
        while index < len(ordered) and ordered[index][0] <= day:
            latest = ordered[index][1]
            index += 1
        # Only if nothing was published before `start`: use the earliest published rate.
        filled[day] = latest if latest is not None else ordered[0][1]
    return filled


def _constant(rate: Decimal, start: date, end: date) -> dict[date, Decimal]:
    return {day: rate for day in _days(start, end)}


def _days(start: date, end: date):
    day = start
    while day <= end:
        yield day
        day += timedelta(days=1)
