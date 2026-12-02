from datetime import date
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from app.domain.services.fx_service import FxError, FxService, load_fx_service
from app.integrations.frankfurter_client import FxUnavailableError
from app.main import create_app

FRI = date(2026, 11, 20)
SAT = date(2026, 11, 21)
SUN = date(2026, 11, 22)
MON = date(2026, 11, 23)
FALLBACK = Decimal("0.91")


class FakeRateSource:
    """Returns fixed rates and records what was requested."""

    def __init__(self, rates=None, error=None):
        self.rates = rates or {}
        self.error = error
        self.calls = []

    def fetch_usd_eur_rates(self, start, end):
        self.calls.append((start, end))
        if self.error:
            raise self.error
        return self.rates


# --- Loading ----------------------------------------------------------------------------


def test_weekend_uses_previous_working_day_rate():
    source = FakeRateSource({FRI: Decimal("0.90"), MON: Decimal("0.92")})
    fx = load_fx_service(source, FRI, MON, FALLBACK)

    assert fx.source == "ecb"
    assert [fx.rate_usd_eur(d) for d in (FRI, SAT, SUN, MON)] == [
        Decimal("0.90"),
        Decimal("0.90"),
        Decimal("0.90"),
        Decimal("0.92"),
    ]


def test_range_starting_on_a_weekend_fetches_a_week_earlier():
    source = FakeRateSource({FRI: Decimal("0.90"), MON: Decimal("0.92")})
    fx = load_fx_service(source, SAT, MON, FALLBACK)

    assert source.calls == [(date(2026, 11, 14), MON)]
    assert fx.rate_usd_eur(SAT) == Decimal("0.90")


def test_days_after_the_last_published_rate_use_the_latest_rate():
    # e.g. today's rate is not published yet
    source = FakeRateSource({FRI: Decimal("0.90")})
    fx = load_fx_service(source, FRI, MON, FALLBACK)

    assert fx.rate_usd_eur(MON) == Decimal("0.90")


def test_dates_outside_the_loaded_range_use_the_nearest_rate():
    fx = FxService({FRI: Decimal("0.90"), MON: Decimal("0.92")}, source="ecb")

    assert fx.rate_usd_eur(date(2026, 1, 1)) == Decimal("0.90")
    assert fx.rate_usd_eur(date(2027, 1, 1)) == Decimal("0.92")


@pytest.mark.parametrize(
    "source",
    [FakeRateSource(error=FxUnavailableError("offline")), FakeRateSource(rates={})],
)
def test_unavailable_rates_fall_back_to_the_fixed_rate(source, caplog):
    fx = load_fx_service(source, FRI, MON, FALLBACK)

    assert fx.source == "fallback"
    assert all(fx.rate_usd_eur(d) == FALLBACK for d in (FRI, SAT, SUN, MON))
    assert "using fallback" in caplog.text


def test_start_after_end_is_rejected():
    with pytest.raises(ValueError):
        load_fx_service(FakeRateSource({FRI: Decimal("0.9")}), MON, FRI, FALLBACK)


# --- Conversion -------------------------------------------------------------------------


@pytest.fixture
def fx():
    return FxService({FRI: Decimal("0.9"), MON: Decimal("0.8")}, source="ecb")


def test_same_currency_is_unchanged(fx):
    assert fx.convert_cents(12345, "EUR", "EUR", FRI) == 12345
    assert fx.convert_cents(12345, "USD", "USD", FRI) == 12345


def test_usd_to_eur_multiplies_by_the_days_rate(fx):
    assert fx.convert_cents(10000, "USD", "EUR", FRI) == 9000
    assert fx.convert_cents(10000, "USD", "EUR", MON) == 8000


def test_eur_to_usd_divides_by_the_days_rate(fx):
    assert fx.convert_cents(9000, "EUR", "USD", FRI) == 10000


def test_conversion_rounds_half_up_to_whole_cents(fx):
    assert fx.convert_cents(1005, "USD", "EUR", FRI) == 905  # 904.5 -> 905
    assert fx.convert_cents(5, "USD", "EUR", FRI) == 5  # 4.5 -> 5
    assert fx.convert_cents(1, "EUR", "USD", FRI) == 1  # 1.11 -> 1


def test_unsupported_currency_is_an_error(fx):
    with pytest.raises(FxError):
        fx.convert_cents(100, "GBP", "EUR", FRI)


def test_empty_rates_are_rejected():
    with pytest.raises(ValueError):
        FxService({}, source="ecb")


# --- Startup ----------------------------------------------------------------------------


def test_app_startup_loads_rates_from_the_rate_source():
    source = FakeRateSource({date(2026, 11, 16): Decimal("0.90794")})
    with TestClient(create_app(rate_source=source)) as client:
        fx = client.app.state.fx

    assert fx.source == "ecb"
    assert fx.rate_usd_eur(date(2026, 11, 29)) == Decimal("0.90794")
    # starts a week before the first day of data (2026-11-16)
    assert source.calls[0][0] == date(2026, 11, 9)
