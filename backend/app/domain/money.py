"""Money helpers. Money is always an integer number of cents (minor units).

Values are parsed through Decimal, never with float arithmetic, so the conversion is exact.
A value with more precision than cents is rejected instead of being silently rounded.
"""

from decimal import Decimal, InvalidOperation

CENT = Decimal("0.01")
MICROS_PER_CENT = 10_000


class MoneyError(ValueError):
    """A value can't be represented exactly as cents."""


def to_cents(value: str | int | float) -> int:
    """Decimal amount ("183.65", 183.65 or 183) -> cents (18365)."""
    try:
        # str() first: str(397.97) == "397.97", while Decimal(397.97) would expose float noise.
        amount = Decimal(str(value).strip())
    except InvalidOperation as exc:
        raise MoneyError(f"Not a money amount: {value!r}") from exc
    if not amount.is_finite():
        raise MoneyError(f"Not a money amount: {value!r}")
    if amount != amount.quantize(CENT):
        raise MoneyError(f"More precision than cents: {value!r}")
    return int(amount * 100)


def micros_to_cents(micros: str | int) -> int:
    """Google Ads micros ("36600000" = 36.60) -> cents (3660)."""
    try:
        amount = int(str(micros).strip())
    except ValueError as exc:
        raise MoneyError(f"Not a micros amount: {micros!r}") from exc
    if amount % MICROS_PER_CENT:
        raise MoneyError(f"Micros not a whole number of cents: {micros!r}")
    return amount // MICROS_PER_CENT


def cents_to_micros(cents: int) -> int:
    """Cents (6000) -> Google Ads micros (60,000,000 = 60.00)."""
    return cents * MICROS_PER_CENT


def cents_to_decimal(cents: int) -> Decimal:
    """Cents (18365) -> decimal amount (Decimal("183.65")), for API output."""
    return (Decimal(cents) / 100).quantize(CENT)
