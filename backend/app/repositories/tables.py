"""SQLAlchemy ORM tables."""

from datetime import date

from sqlalchemy import Date, Float, Integer, String
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class CampaignDailyMetric(Base):
    """One row per (platform, campaign, day), mirroring the unified schema.

    The composite primary key makes duplicate rows impossible at the database level.
    `spend` and `conversion_value` are integer cents.
    """

    __tablename__ = "campaign_daily_metrics"

    platform: Mapped[str] = mapped_column(String(16), primary_key=True)
    campaign_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    date: Mapped[date] = mapped_column(Date, primary_key=True)
    campaign_name: Mapped[str] = mapped_column(String(255))
    campaign_type: Mapped[str] = mapped_column(String(16))
    status: Mapped[str] = mapped_column(String(16))
    spend: Mapped[int] = mapped_column(Integer)
    impressions: Mapped[int] = mapped_column(Integer)
    clicks: Mapped[int] = mapped_column(Integer)
    ctr: Mapped[float] = mapped_column(Float)
    conversions: Mapped[float] = mapped_column(Float)
    conversion_value: Mapped[int | None] = mapped_column(Integer, nullable=True)
    currency: Mapped[str] = mapped_column(String(3))
