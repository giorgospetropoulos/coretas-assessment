from decimal import Decimal

import pytest

from app.domain.money import (
    MoneyError,
    cents_to_decimal,
    cents_to_micros,
    micros_to_cents,
    to_cents,
)


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("183.65", 18365),
        ("0.00", 0),
        ("0", 0),
        (" 12.5 ", 1250),
        (397.97, 39797),  # float input: no binary drift (397.97 * 100 == 39796.99999...)
        (0.1, 10),
        (100, 10000),
    ],
)
def test_to_cents(value, expected):
    assert to_cents(value) == expected


@pytest.mark.parametrize("value", ["1.005", 0.001, "abc", "", "NaN", "inf"])
def test_to_cents_rejects_values_that_are_not_exact_cents(value):
    with pytest.raises(MoneyError):
        to_cents(value)


@pytest.mark.parametrize(
    ("micros", "expected"),
    [("36600000", 3660), ("0", 0), (10_000, 1), ("1234560000", 123456)],
)
def test_micros_to_cents(micros, expected):
    assert micros_to_cents(micros) == expected


@pytest.mark.parametrize("micros", ["36600001", "1.5", "abc"])
def test_micros_to_cents_rejects_invalid_values(micros):
    with pytest.raises(MoneyError):
        micros_to_cents(micros)


def test_cents_to_decimal():
    assert cents_to_decimal(18365) == Decimal("183.65")
    assert str(cents_to_decimal(0)) == "0.00"
    assert str(cents_to_decimal(5)) == "0.05"


def test_sum_of_cents_is_exact_where_float_sum_is_not():
    amounts = ["0.10", "0.20"] * 500
    assert sum(to_cents(a) for a in amounts) == 15000
    assert sum(float(a) for a in amounts) != 150.0


def test_cents_to_micros_is_the_inverse_of_micros_to_cents():
    assert cents_to_micros(6000) == 60_000_000
    assert micros_to_cents(str(cents_to_micros(3660))) == 3660
