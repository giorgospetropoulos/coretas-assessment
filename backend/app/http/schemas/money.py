"""Money in the API: decimal amounts with 2 decimals, sent as JSON numbers."""

from decimal import Decimal
from typing import Annotated

from pydantic import Field, PlainSerializer

from app.domain.money import cents_to_decimal

# A request/response amount with at most 2 decimals, serialized as a JSON number.
Money = Annotated[
    Decimal,
    Field(decimal_places=2),
    PlainSerializer(float, return_type=float, when_used="json"),
]


def amount(cents: int) -> float:
    """Cents -> exact 2-decimal value (e.g. 3524.31) for a response field."""
    return float(cents_to_decimal(cents))
