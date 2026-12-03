"""Settings validation. Other required values come from the test environment (conftest.py)."""

from decimal import Decimal

import pytest
from pydantic import ValidationError

from app.config import Settings


@pytest.mark.parametrize("rate", ["0", "-1", "-0.5"])
def test_the_fx_fallback_rate_must_be_positive(rate):
    with pytest.raises(ValidationError, match="fx_fallback_usd_eur"):
        Settings(fx_fallback_usd_eur=rate)


def test_a_positive_fx_fallback_rate_is_accepted():
    assert Settings(fx_fallback_usd_eur="0.91").fx_fallback_usd_eur == Decimal("0.91")
