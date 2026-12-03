"""Dashboard report: one summary per campaign over a date range, plus a totals row.

`build_campaign_report` is pure logic: it gets each campaign's latest row (current name,
type, status and currency) and the daily rows inside the range. `load_campaign_report`
fetches those rows from the repository and builds the report. Money stays in integer cents,
converted per day into the report currency.
"""

from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, timedelta

from app.domain.models import CampaignStatus, CampaignType, Platform, UnifiedRow
from app.domain.services.fx_service import FxService, FxSource
from app.domain.services.normalization import compute_ctr
from app.repositories.metrics_repository import MetricsRepository

DEFAULT_RANGE_DAYS = 7


@dataclass(frozen=True)
class CampaignSummary:
    """The unified schema without `date`, summed over the range, in the report currency."""

    platform: Platform
    campaign_id: str
    campaign_name: str
    campaign_type: CampaignType
    status: CampaignStatus
    spend: int  # cents
    impressions: int
    clicks: int
    ctr: float
    conversions: float
    conversion_value: int | None  # cents; None when no row in the range reports a value
    currency: str


@dataclass(frozen=True)
class ReportTotals:
    spend: int  # cents
    impressions: int
    clicks: int
    ctr: float
    conversion_value: int  # cents; sum of reported values only (conversions are not added)
    currency: str


@dataclass(frozen=True)
class CampaignReport:
    start: date
    end: date
    currency: str
    fx_source: FxSource
    campaigns: list[CampaignSummary]
    totals: ReportTotals


def default_date_range(end: date) -> tuple[date, date]:
    """The 7 days ending on `end`, `end` included."""
    return end - timedelta(days=DEFAULT_RANGE_DAYS - 1), end


def last_data_date(repository: MetricsRepository, fallback: date) -> date:
    """The last day with data: the latest day any campaign had impressions or spend.

    Campaigns created from a media plan have zero metrics, so they don't move it. With no
    data at all, `fallback` (today) is used.
    """
    return repository.fetch_last_delivery_date() or fallback


def load_campaign_report(
    repository: MetricsRepository,
    start: date,
    end: date,
    currency: str,
    fx: FxService,
    platform: Platform | None = None,
    campaign_type: CampaignType | None = None,
) -> CampaignReport:
    """Fetch the rows for [start, end] and build the report (used by the dashboard and insights)."""
    return build_campaign_report(
        latest_rows=repository.fetch_latest_per_campaign(),
        rows_in_range=repository.fetch_rows_between(start, end),
        start=start,
        end=end,
        currency=currency,
        fx=fx,
        platform=platform,
        campaign_type=campaign_type,
    )


def build_campaign_report(
    latest_rows: Iterable[UnifiedRow],
    rows_in_range: Iterable[UnifiedRow],
    start: date,
    end: date,
    currency: str,
    fx: FxService,
    platform: Platform | None = None,
    campaign_type: CampaignType | None = None,
) -> CampaignReport:
    """Summarize every campaign over [start, end].

    `latest_rows`: one row per campaign (its latest day). Every campaign is listed, with
    its current name, type and status, even if it has no rows in the range (zeros).
    `rows_in_range`: the daily rows with start <= date <= end.
    """
    rows_by_campaign: dict[tuple[str, str], list[UnifiedRow]] = defaultdict(list)
    for row in rows_in_range:
        rows_by_campaign[(row.platform, row.campaign_id)].append(row)

    campaigns = [
        _summarize(
            latest, rows_by_campaign.get((latest.platform, latest.campaign_id), []), currency, fx
        )
        for latest in latest_rows
        if (platform is None or latest.platform == platform)
        and (campaign_type is None or latest.campaign_type == campaign_type)
    ]
    campaigns.sort(key=lambda c: (c.platform, c.campaign_name.lower(), c.campaign_id))

    return CampaignReport(
        start=start,
        end=end,
        currency=currency,
        fx_source=fx.source,
        campaigns=campaigns,
        totals=_totals(campaigns, currency),
    )


def _summarize(
    latest: UnifiedRow,
    rows: list[UnifiedRow],
    currency: str,
    fx: FxService,
) -> CampaignSummary:
    impressions = sum(row.impressions for row in rows)
    clicks = sum(row.clicks for row in rows)
    # Each day is converted at that day's rate, then summed.
    spend = sum(fx.convert_cents(row.spend, row.currency, currency, row.date) for row in rows)
    values = [
        fx.convert_cents(row.conversion_value, row.currency, currency, row.date)
        for row in rows
        if row.conversion_value is not None
    ]
    return CampaignSummary(
        platform=latest.platform,
        campaign_id=latest.campaign_id,
        campaign_name=latest.campaign_name,
        campaign_type=latest.campaign_type,
        status=latest.status,
        spend=spend,
        impressions=impressions,
        clicks=clicks,
        ctr=compute_ctr(clicks, impressions),
        # Fractional (Google attribution): round away float noise from summing.
        conversions=round(sum(row.conversions for row in rows), 2),
        conversion_value=sum(values) if values else None,
        currency=currency,
    )


def _totals(campaigns: list[CampaignSummary], currency: str) -> ReportTotals:
    impressions = sum(c.impressions for c in campaigns)
    clicks = sum(c.clicks for c in campaigns)
    return ReportTotals(
        spend=sum(c.spend for c in campaigns),
        impressions=impressions,
        clicks=clicks,
        ctr=compute_ctr(clicks, impressions),
        conversion_value=sum(
            c.conversion_value for c in campaigns if c.conversion_value is not None
        ),
        currency=currency,
    )
