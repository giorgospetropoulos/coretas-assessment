from datetime import date

import pytest

from app.domain.models import UnifiedRow
from app.domain.services.normalization import (
    META_LEADS,
    META_PURCHASE_VALUE,
    META_PURCHASES,
    compute_ctr,
    normalize_google_record,
    normalize_google_report,
    normalize_meta_record,
    normalize_meta_report,
)

# --- Helpers: records shaped like the provided files ------------------------------------


def google_record(*, campaign=None, metrics=None, day="2026-11-16", currency="EUR"):
    return {
        "customer": {"id": "7341982265", "currencyCode": currency},
        "campaign": {
            "resourceName": "customers/7341982265/campaigns/21458730011",
            "id": "21458730011",
            "name": "PMax | Running Shoes",
            "advertisingChannelType": "PERFORMANCE_MAX",
            "status": "ENABLED",
            **(campaign or {}),
        },
        "metrics": {
            "costMicros": "36600000",
            "impressions": "9912",
            "clicks": "120",
            "conversions": 4.0,
            "conversionsValue": 397.97,
            **(metrics or {}),
        },
        "segments": {"date": day},
    }


def meta_record(**overrides):
    record = {
        "date_start": "2026-11-16",
        "date_stop": "2026-11-16",
        "account_id": "act_918273645501",
        "account_currency": "EUR",
        "campaign_id": "120214857360010471",
        "campaign_name": "Sales | Running Shoes | Advantage+",
        "objective": "OUTCOME_SALES",
        "effective_status": "ACTIVE",
        "spend": "183.65",
        "impressions": "20878",
        "clicks": "476",
        "inline_link_clicks": "228",
        "ctr": "2.279912",
        META_PURCHASES: "5",
        META_PURCHASE_VALUE: "451.08",
        META_LEADS: "",
    }
    record.update(overrides)
    return record


def meta_leads_record(**overrides):
    return meta_record(
        campaign_id="120214857360010478",
        campaign_name="Leads | Newsletter Signup",
        objective="OUTCOME_LEADS",
        **{META_PURCHASES: "", META_PURCHASE_VALUE: "", META_LEADS: "14"},
        **overrides,
    )


def issue_kinds(result):
    return [issue.kind for issue in result.issues]


# --- CTR ---------------------------------------------------------------------------------


def test_ctr_is_clicks_over_impressions():
    assert compute_ctr(120, 9912) == pytest.approx(0.012106537530266344)


@pytest.mark.parametrize("clicks", [0, 5])
def test_ctr_is_zero_without_impressions(clicks):
    assert compute_ctr(clicks, 0) == 0.0


# --- Google ------------------------------------------------------------------------------


def test_google_record_maps_to_unified_row():
    assert normalize_google_record(google_record()) == UnifiedRow(
        platform="google",
        campaign_id="21458730011",
        campaign_name="PMax | Running Shoes",
        campaign_type="pmax",
        status="active",
        date=date(2026, 11, 16),
        spend=3660,  # 36,600,000 micros = 36.60
        impressions=9912,  # string in the source
        clicks=120,
        ctr=120 / 9912,
        conversions=4.0,
        conversion_value=39797,
        currency="EUR",
    )


def test_google_search_and_paused_mapping():
    row = normalize_google_record(
        google_record(campaign={"advertisingChannelType": "SEARCH", "status": "PAUSED"})
    )
    assert (row.campaign_type, row.status) == ("search", "paused")


def test_google_zero_day_keeps_reported_zero_value_and_zero_ctr():
    row = normalize_google_record(
        google_record(
            metrics={
                "costMicros": "0",
                "impressions": "0",
                "clicks": "0",
                "conversions": 0,
                "conversionsValue": 0,
            }
        )
    )
    assert row.spend == 0
    assert row.ctr == 0.0
    assert row.conversions == 0.0
    assert row.conversion_value == 0  # reported as 0, so not None


def test_google_missing_value_means_not_reported():
    record = google_record()
    del record["metrics"]["conversionsValue"]
    assert normalize_google_record(record).conversion_value is None


def test_google_fractional_conversions_are_kept():
    assert normalize_google_record(google_record(metrics={"conversions": 3.42})).conversions == 3.42


# --- Meta --------------------------------------------------------------------------------


def test_meta_sales_record_maps_to_unified_row():
    assert normalize_meta_record(meta_record()) == UnifiedRow(
        platform="meta",
        campaign_id="120214857360010471",
        campaign_name="Sales | Running Shoes | Advantage+",
        campaign_type="sales",
        status="active",
        date=date(2026, 11, 16),
        spend=18365,
        impressions=20878,
        clicks=228,  # inline_link_clicks, not the 476 "clicks"
        ctr=228 / 20878,  # computed by us, not Meta's 2.279912 (%)
        conversions=5.0,
        conversion_value=45108,
        currency="EUR",
    )


def test_meta_leads_record_counts_leads_and_has_no_value():
    row = normalize_meta_record(meta_leads_record())
    assert row.campaign_type == "leads"
    assert row.conversions == 14.0
    assert row.conversion_value is None


def test_meta_sales_with_empty_value_cell_is_not_reported():
    row = normalize_meta_record(meta_record(**{META_PURCHASES: "", META_PURCHASE_VALUE: ""}))
    assert row.conversions == 0.0
    assert row.conversion_value is None


def test_meta_zero_impression_day():
    row = normalize_meta_record(
        meta_record(
            spend="0.00",
            impressions="0",
            clicks="0",
            inline_link_clicks="0",
            ctr="0",
            **{META_PURCHASES: "0", META_PURCHASE_VALUE: "0.00"},
        )
    )
    assert row.ctr == 0.0
    assert row.spend == 0
    assert row.conversion_value == 0


def test_meta_keeps_usd_currency():
    row = normalize_meta_record(meta_record(account_currency="USD", spend="84.70"))
    assert (row.currency, row.spend) == ("USD", 8470)


# --- Report-level rules ------------------------------------------------------------------


def test_google_exact_duplicate_is_dropped():
    record = google_record(day="2026-11-25")
    result = normalize_google_report({"results": [record, record]})

    assert len(result.rows) == 1
    assert issue_kinds(result) == ["duplicate_row"]


def test_google_conflicting_duplicate_keeps_the_first():
    first = google_record(day="2026-11-25")
    second = google_record(day="2026-11-25", metrics={"clicks": "999"})
    result = normalize_google_report({"results": [first, second]})

    assert [row.clicks for row in result.rows] == [120]
    assert issue_kinds(result) == ["conflicting_duplicate"]


def test_same_day_for_different_campaigns_is_not_a_duplicate():
    other = google_record(campaign={"id": "21458730012", "name": "PMax | Sports Bags"})
    result = normalize_google_report({"results": [google_record(), other]})

    assert len(result.rows) == 2
    assert result.issues == []


def test_meta_total_row_is_dropped():
    total = meta_record(
        date_stop="2026-11-29",
        account_id="",
        account_currency="",
        campaign_id="",
        campaign_name="Total",
        objective="",
        effective_status="",
        spend="14120.19",
    )
    result = normalize_meta_report([meta_record(), total])

    assert len(result.rows) == 1
    assert issue_kinds(result) == ["summary_row"]
    assert "line 3" in result.issues[0].detail


def test_meta_multi_day_row_is_rejected():
    result = normalize_meta_report([meta_record(date_stop="2026-11-17")])

    assert result.rows == []
    assert issue_kinds(result) == ["not_daily"]


@pytest.mark.parametrize(
    ("record", "kind"),
    [
        (google_record(campaign={"advertisingChannelType": "DISPLAY"}), "unknown_type"),
        (google_record(campaign={"status": "REMOVED"}), "unknown_status"),
        (google_record(metrics={"conversionsValue": 1.005}), "invalid_value"),
        (google_record(metrics={"costMicros": "36600001"}), "invalid_value"),
        (google_record(metrics={"impressions": "lots"}), "invalid_value"),
        (google_record(day="2026-13-01"), "invalid_value"),
    ],
)
def test_invalid_google_record_is_skipped_with_issue(record, kind):
    result = normalize_google_report({"results": [record, google_record(day="2026-11-17")]})

    assert len(result.rows) == 1  # the valid record is still loaded
    assert issue_kinds(result) == [kind]


def test_meta_record_with_missing_column_is_skipped_with_issue():
    record = meta_record()
    del record["inline_link_clicks"]
    result = normalize_meta_report([record])

    assert result.rows == []
    assert issue_kinds(result) == ["missing_field"]
