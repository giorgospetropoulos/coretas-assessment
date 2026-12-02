"""Database access for daily campaign metrics. Database operations only."""

from dataclasses import asdict

from sqlalchemy.orm import Session

from app.domain.models import UnifiedRow
from app.repositories.tables import CampaignDailyMetric


class MetricsRepository:
    def __init__(self, session: Session):
        self._session = session

    def add_all(self, rows: list[UnifiedRow]) -> None:
        # UnifiedRow fields and table columns have the same names.
        self._session.add_all(CampaignDailyMetric(**asdict(row)) for row in rows)
        self._session.commit()
