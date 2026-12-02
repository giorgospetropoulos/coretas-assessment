"""Domain models shared by all services."""

from dataclasses import dataclass
from datetime import date
from typing import Literal

Platform = Literal["google", "meta"]
CampaignType = Literal["pmax", "search", "sales", "leads"]
CampaignStatus = Literal["active", "paused", "created", "failed"]


@dataclass(frozen=True)
class UnifiedRow:
    """One day of one campaign, in the unified schema from the brief.

    Field names match the schema exactly. Money fields (`spend`, `conversion_value`) are
    integer cents; they become decimal amounts only at the HTTP boundary.
    `conversion_value` is None when the platform doesn't report a value (not the same as 0).
    """

    platform: Platform
    campaign_id: str
    campaign_name: str
    campaign_type: CampaignType
    status: CampaignStatus
    date: date
    spend: int
    impressions: int
    clicks: int
    ctr: float
    conversions: float
    conversion_value: int | None
    currency: str
