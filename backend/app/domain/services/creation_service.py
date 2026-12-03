"""Create the planned campaign on Google and on Meta. The ad platform calls are mocked.

For each platform, independently: map the plan to that platform's request body, "submit"
it (log the body and return a mock ID, or fail on purpose), and store the campaign with
status `created` or `failed` and zero metrics, so it appears in the dashboard.
One platform failing never blocks the other.
"""

import json
import logging
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from typing import Any, Literal

from app.domain.models import CampaignType, Platform, UnifiedRow
from app.domain.plan import PLAN_CURRENCY, MediaPlan, campaign_name
from app.domain.services.mapping.google_mapper import map_to_google
from app.domain.services.mapping.meta_mapper import map_to_meta
from app.repositories.metrics_repository import MetricsRepository

CreationStatus = Literal["created", "failed"]
FailureSetting = Literal["none", "google", "meta", "both"]

PLATFORMS: tuple[Platform, ...] = ("google", "meta")
PLATFORM_LABELS: dict[Platform, str] = {"google": "Google", "meta": "Meta"}
MAPPERS: dict[Platform, Callable[[MediaPlan], dict[str, Any]]] = {
    "google": map_to_google,
    "meta": map_to_meta,
}

logger = logging.getLogger(__name__)

# Shown to the user for failures that aren't the platform's answer (i.e. bugs).
UNEXPECTED_ERROR = "Unexpected error while creating the campaign"
SAVE_ERROR = "Could not save the campaign"


class PlatformError(RuntimeError):
    """The ad platform rejected or failed the request."""


@dataclass(frozen=True)
class PlatformResult:
    platform: Platform
    status: CreationStatus
    campaign_id: str  # the platform's (mock) ID, or a local ID when creation failed
    campaign_name: str
    request_body: dict[str, Any] | None  # None if the plan couldn't even be mapped
    error: str | None


@dataclass(frozen=True)
class CreationResult:
    google: PlatformResult
    meta: PlatformResult


def failure_targets(setting: FailureSetting) -> frozenset[Platform]:
    """Which platforms should fail on purpose (SIMULATE_FAILURE / ?simulate_failure=)."""
    if setting == "both":
        return frozenset(PLATFORMS)
    return frozenset(p for p in PLATFORMS if p == setting)  # "none" matches no platform


def create_campaigns(
    plan: MediaPlan,
    repository: MetricsRepository,
    fail_on: frozenset[Platform],
    today: date,
) -> CreationResult:
    google, meta = (_create_on(p, plan, repository, fail_on, today) for p in PLATFORMS)
    return CreationResult(google=google, meta=meta)


def _create_on(
    platform: Platform,
    plan: MediaPlan,
    repository: MetricsRepository,
    fail_on: frozenset[Platform],
    today: date,
) -> PlatformResult:
    name = campaign_name(plan)
    body: dict[str, Any] | None = None
    error: str | None = None
    label = PLATFORM_LABELS[platform]
    try:
        body = MAPPERS[platform](plan)
        campaign_id = _submit(platform, body, fail_on)
        status: CreationStatus = "created"
    except PlatformError as exc:  # the platform said no: its message is meant for the user
        logger.warning("%s campaign creation failed: %s", label, exc)
        campaign_id = f"failed-{platform}-{_short_id()}"
        status = "failed"
        error = str(exc)
    except Exception:  # a bug: details go to the log only, never to the client
        logger.exception("%s campaign creation failed unexpectedly", label)
        campaign_id = f"failed-{platform}-{_short_id()}"
        status = "failed"
        error = UNEXPECTED_ERROR
    # Either way one platform failing must not block the other.

    # Stored either way, so the dashboard shows the campaign and its status.
    try:
        repository.add_all([_new_campaign_row(platform, plan, campaign_id, name, status, today)])
    except Exception:  # a database error must not block the other platform either
        logger.exception("%s campaign %s could not be saved", label, campaign_id)
        status = "failed"
        error = SAVE_ERROR
    return PlatformResult(
        platform=platform,
        status=status,
        campaign_id=campaign_id,
        campaign_name=name,
        request_body=body,
        error=error,
    )


def _submit(platform: Platform, body: dict[str, Any], fail_on: frozenset[Platform]) -> str:
    """Mock of the platform API call: log the request body and return a mock campaign ID.

    A real integration would send `body` with the platform's SDK here.
    """
    label = PLATFORM_LABELS[platform]
    logger.info("%s create request: %s", label, json.dumps(body))
    if platform in fail_on:
        raise PlatformError(f"Simulated {label} failure")
    return f"{platform}-{_short_id()}"


def _new_campaign_row(
    platform: Platform,
    plan: MediaPlan,
    campaign_id: str,
    name: str,
    status: CreationStatus,
    today: date,
) -> UnifiedRow:
    campaign_type: CampaignType = "pmax" if platform == "google" else plan.objective
    return UnifiedRow(
        platform=platform,
        campaign_id=campaign_id,
        campaign_name=name,
        campaign_type=campaign_type,
        status=status,
        date=today,
        spend=0,
        impressions=0,
        clicks=0,
        ctr=0.0,
        conversions=0.0,
        conversion_value=None,  # nothing reported yet
        currency=PLAN_CURRENCY,
    )


def _short_id() -> str:
    return uuid.uuid4().hex[:10]
