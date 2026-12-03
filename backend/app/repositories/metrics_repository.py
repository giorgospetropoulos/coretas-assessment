"""Database access for daily campaign metrics. Database operations only."""

from dataclasses import asdict, fields
from datetime import date

from sqlalchemy import and_, func, select
from sqlalchemy.orm import Session

from app.domain.models import UnifiedRow
from app.repositories.tables import CampaignDailyMetric

_UNIFIED_FIELDS = [f.name for f in fields(UnifiedRow)]


class MetricsRepository:
    def __init__(self, session: Session):
        self._session = session

    def add_all(self, rows: list[UnifiedRow]) -> None:
        # UnifiedRow fields and table columns have the same names.
        try:
            self._session.add_all(CampaignDailyMetric(**asdict(row)) for row in rows)
            self._session.commit()
        except Exception:
            # Undo the failed transaction so the session can still be used afterwards.
            self._session.rollback()
            raise

    def fetch_rows_between(self, start: date, end: date) -> list[UnifiedRow]:
        """Every daily row with start <= date <= end (both inclusive)."""
        query = (
            select(CampaignDailyMetric)
            .where(CampaignDailyMetric.date.between(start, end))
            .order_by(
                CampaignDailyMetric.platform,
                CampaignDailyMetric.campaign_id,
                CampaignDailyMetric.date,
            )
        )
        return [_to_unified_row(row) for row in self._session.scalars(query)]

    def fetch_last_delivery_date(self) -> date | None:
        """The latest date with any impressions or spend; None when there is none."""
        query = select(func.max(CampaignDailyMetric.date)).where(
            (CampaignDailyMetric.impressions > 0) | (CampaignDailyMetric.spend > 0)
        )
        return self._session.scalar(query)

    def fetch_latest_per_campaign(self) -> list[UnifiedRow]:
        """One row per campaign: the row with the campaign's latest date."""
        latest = (
            select(
                CampaignDailyMetric.platform,
                CampaignDailyMetric.campaign_id,
                func.max(CampaignDailyMetric.date).label("latest_date"),
            )
            .group_by(CampaignDailyMetric.platform, CampaignDailyMetric.campaign_id)
            .subquery()
        )
        query = (
            select(CampaignDailyMetric)
            .join(
                latest,
                and_(
                    CampaignDailyMetric.platform == latest.c.platform,
                    CampaignDailyMetric.campaign_id == latest.c.campaign_id,
                    CampaignDailyMetric.date == latest.c.latest_date,
                ),
            )
            .order_by(CampaignDailyMetric.platform, CampaignDailyMetric.campaign_id)
        )
        return [_to_unified_row(row) for row in self._session.scalars(query)]


def _to_unified_row(row: CampaignDailyMetric) -> UnifiedRow:
    return UnifiedRow(**{name: getattr(row, name) for name in _UNIFIED_FIELDS})
