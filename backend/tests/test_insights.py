from app.domain.services.insights_service import generate_insights, low_ctr_rule, low_value_rule
from tests.factories import campaign_report, campaign_summary


def meta(campaign_id, **overrides):
    values = dict(
        platform="meta",
        campaign_id=campaign_id,
        campaign_name=f"Meta {campaign_id}",
        campaign_type="sales",
    )
    values.update(overrides)
    return campaign_summary(**values)


def google(campaign_id, **overrides):
    values = dict(platform="google", campaign_id=campaign_id, campaign_name=f"Google {campaign_id}")
    values.update(overrides)
    return campaign_summary(**values)


# --- Low CTR ----------------------------------------------------------------------------


def test_low_ctr_fires_below_half_the_platform_average():
    # average = 40 / 3000 = 1.33%; "low" CTR = 5 / 1000 = 0.50% < 0.67%
    report = campaign_report(
        [
            meta("low", impressions=1000, clicks=5),
            meta("a", impressions=1000, clicks=15),
            meta("b", impressions=1000, clicks=20),
        ]
    )

    [insight] = low_ctr_rule(report)

    assert (insight.rule, insight.platform, insight.campaign_id) == ("low_ctr", "meta", "low")
    assert insight.issue == "Low CTR on Meta"
    assert insight.suggestion == "Refresh the creative or narrow the targeting of 'Meta low'"
    assert insight.reason == (
        "CTR 0.50% vs Meta average 1.33% over 2026-11-23..2026-11-29 (1,000 impressions)"
    )


def test_low_ctr_does_not_fire_at_exactly_half():
    # average = 40 / 2000 = 2%; campaign CTR = 1% is exactly half, not below
    report = campaign_report(
        [meta("half", impressions=1000, clicks=10), meta("other", impressions=1000, clicks=30)]
    )
    assert low_ctr_rule(report) == []


def test_low_ctr_needs_at_least_1000_impressions():
    big = meta("big", impressions=10000, clicks=200)
    too_few = campaign_report([meta("small", impressions=999, clicks=0), big])
    exactly = campaign_report([meta("small", impressions=1000, clicks=0), big])

    assert low_ctr_rule(too_few) == []
    assert [i.campaign_id for i in low_ctr_rule(exactly)] == ["small"]


def test_low_ctr_compares_each_campaign_with_its_own_platform():
    # 1% is low for Google (average 3.5%) but normal for Meta (average ~1%)
    report = campaign_report(
        [
            google("g-low", impressions=1000, clicks=10),
            google("g-high", impressions=1000, clicks=60),
            meta("m1", impressions=1000, clicks=10),
            meta("m2", impressions=1000, clicks=11),
        ]
    )
    assert [i.campaign_id for i in low_ctr_rule(report)] == ["g-low"]


def test_low_ctr_skips_a_platform_without_impressions():
    report = campaign_report(
        [meta("a", impressions=0, clicks=0), meta("b", impressions=0, clicks=0)]
    )
    assert low_ctr_rule(report) == []


# --- Low value --------------------------------------------------------------------------


def test_low_value_fires_below_half_the_platform_average():
    # Meta average = 450,000 / 200,000 = 2.25 per EUR; "poor" returns 0.50 < 1.125
    report = campaign_report(
        [
            meta("poor", spend=100000, conversion_value=50000),
            meta("good", spend=100000, conversion_value=400000),
        ]
    )

    [insight] = low_value_rule(report)

    assert (insight.rule, insight.platform, insight.campaign_id) == ("low_value", "meta", "poor")
    assert insight.issue == "Low return on Meta"
    assert insight.suggestion == "Reduce the budget of 'Meta poor' or pause it"
    assert insight.reason == (
        "Returns 0.50 EUR per EUR vs Meta average 2.25 over 2026-11-23..2026-11-29 "
        "(spend 1,000.00 EUR)"
    )


def test_low_value_uses_the_report_currency():
    report = campaign_report(
        [
            meta("poor", spend=100000, conversion_value=50000),
            meta("good", spend=100000, conversion_value=400000),
        ],
        currency="USD",
    )
    assert "Returns 0.50 USD per USD" in low_value_rule(report)[0].reason
    assert "(spend 1,000.00 USD)" in low_value_rule(report)[0].reason


def test_low_value_does_not_fire_at_exactly_half():
    # average = 300,000 / 200,000 = 1.5; "half" returns 0.75, exactly half
    report = campaign_report(
        [
            meta("half", spend=100000, conversion_value=75000),
            meta("other", spend=100000, conversion_value=225000),
        ]
    )
    assert low_value_rule(report) == []


def test_low_value_needs_at_least_100_of_spend():
    good = meta("good", spend=100000, conversion_value=900000)
    too_little = campaign_report([meta("small", spend=9999, conversion_value=0), good])
    exactly = campaign_report([meta("small", spend=10000, conversion_value=0), good])

    assert low_value_rule(too_little) == []
    assert [i.campaign_id for i in low_value_rule(exactly)] == ["small"]


def test_low_value_compares_each_campaign_with_its_own_platform():
    # 2.00 per EUR is low for Google (average 6.00) but fine for Meta (average 2.00)
    report = campaign_report(
        [
            google("g-low", spend=100000, conversion_value=200000),
            google("g-high", spend=100000, conversion_value=1000000),
            meta("m1", spend=100000, conversion_value=200000),
        ]
    )
    assert [i.campaign_id for i in low_value_rule(report)] == ["g-low"]


def test_campaigns_without_value_are_never_flagged_or_averaged():
    leads = meta("leads", campaign_type="leads", spend=500000, conversion_value=None)
    report = campaign_report(
        [
            leads,
            meta("poor", spend=100000, conversion_value=50000),
            meta("good", spend=100000, conversion_value=400000),
        ]
    )
    # Without the leads spend the average is 450,000 / 200,000 = 2.25, so "poor" (0.50) is
    # flagged. Counting the leads spend would drop it to 0.64 and hide the problem.
    [insight] = low_value_rule(report)
    assert insight.campaign_id == "poor"
    assert "Meta average 2.25" in insight.reason


def test_low_value_skips_a_platform_without_valued_spend():
    report = campaign_report([meta("leads", campaign_type="leads", conversion_value=None)])
    assert low_value_rule(report) == []


# --- All rules --------------------------------------------------------------------------


def test_generate_insights_runs_every_rule_in_order():
    report = campaign_report(
        [
            meta("weak", impressions=10000, clicks=10, spend=100000, conversion_value=10000),
            meta("ok", impressions=10000, clicks=200, spend=100000, conversion_value=400000),
        ]
    )

    assert [(i.rule, i.campaign_id) for i in generate_insights(report)] == [
        ("low_ctr", "weak"),
        ("low_value", "weak"),
    ]
