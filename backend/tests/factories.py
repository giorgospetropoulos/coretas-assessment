"""Small builders for test data."""

from datetime import date

from app.domain.models import UnifiedRow


def unified_row(**overrides) -> UnifiedRow:
    values = dict(
        platform="google",
        campaign_id="g1",
        campaign_name="PMax | Test",
        campaign_type="pmax",
        status="active",
        date=date(2026, 11, 23),
        spend=10000,
        impressions=1000,
        clicks=10,
        ctr=0.01,
        conversions=1.0,
        conversion_value=20000,
        currency="EUR",
    )
    values.update(overrides)
    return UnifiedRow(**values)
