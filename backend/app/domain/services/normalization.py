"""Turn raw Google Ads and Meta Ads records into unified rows.

Pure functions: no file, database or network access. Input is already-parsed data
(the Google JSON payload, the Meta CSV rows as dicts). A record that can't be normalized is
skipped and reported as a DataIssue instead of stopping the whole load.
"""

from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field
from datetime import date
from typing import Any

from app.domain.models import CampaignStatus, CampaignType, Platform, UnifiedRow
from app.domain.money import micros_to_cents, to_cents

GOOGLE_CAMPAIGN_TYPES: dict[str, CampaignType] = {
    "PERFORMANCE_MAX": "pmax",
    "SEARCH": "search",
}
GOOGLE_STATUSES: dict[str, CampaignStatus] = {
    "ENABLED": "active",
    "PAUSED": "paused",
}
META_CAMPAIGN_TYPES: dict[str, CampaignType] = {
    "OUTCOME_SALES": "sales",
    "OUTCOME_LEADS": "leads",
}
META_STATUSES: dict[str, CampaignStatus] = {
    "ACTIVE": "active",
    "PAUSED": "paused",
}

META_PURCHASES = "actions:offsite_conversion.fb_pixel_purchase"
META_PURCHASE_VALUE = "action_values:offsite_conversion.fb_pixel_purchase"
META_LEADS = "actions:lead"


@dataclass(frozen=True)
class DataIssue:
    """A source record that was dropped or could not be used, and why."""

    platform: Platform
    kind: str
    detail: str


@dataclass
class NormalizationResult:
    rows: list[UnifiedRow] = field(default_factory=list)
    issues: list[DataIssue] = field(default_factory=list)


class RowError(ValueError):
    """A record can't be turned into a unified row."""

    def __init__(self, kind: str, detail: str):
        super().__init__(detail)
        self.kind = kind


def compute_ctr(clicks: int, impressions: int) -> float:
    """CTR = clicks / impressions; 0 when there are no impressions."""
    return clicks / impressions if impressions else 0.0


# --- Google Ads --------------------------------------------------------------------------


def normalize_google_record(record: Mapping[str, Any]) -> UnifiedRow:
    customer = record["customer"]
    campaign = record["campaign"]
    metrics = record["metrics"]

    impressions = _parse_count(metrics["impressions"])
    clicks = _parse_count(metrics["clicks"])
    value = metrics.get("conversionsValue")

    return UnifiedRow(
        platform="google",
        campaign_id=_require_text(campaign["id"], "campaign.id"),
        campaign_name=_require_text(campaign["name"], "campaign.name"),
        campaign_type=_lookup(GOOGLE_CAMPAIGN_TYPES, campaign["advertisingChannelType"], "type"),
        status=_lookup(GOOGLE_STATUSES, campaign["status"], "status"),
        date=_parse_date(record["segments"]["date"]),
        spend=micros_to_cents(metrics["costMicros"]),
        impressions=impressions,
        clicks=clicks,
        ctr=compute_ctr(clicks, impressions),
        conversions=_parse_decimal_count(metrics.get("conversions", 0)),
        # A missing value means "not reported"; a reported 0 stays 0.
        conversion_value=None if value is None else to_cents(value),
        currency=_parse_currency(customer["currencyCode"]),
    )


def normalize_google_report(payload: Mapping[str, Any]) -> NormalizationResult:
    builder = _ResultBuilder("google")
    for index, record in enumerate(payload.get("results", [])):
        builder.add(f"results[{index}]", normalize_google_record, record)
    return builder.result


# --- Meta Ads ----------------------------------------------------------------------------


def normalize_meta_record(record: Mapping[str, str]) -> UnifiedRow:
    day = _parse_date(record["date_start"])
    if _parse_date(record["date_stop"]) != day:
        raise RowError(
            "not_daily",
            f"covers {record['date_start']}..{record['date_stop']}, not a single day",
        )

    campaign_type = _lookup(META_CAMPAIGN_TYPES, record["objective"], "type")
    if campaign_type == "sales":
        conversions = _parse_decimal_count(record.get(META_PURCHASES))
        value_cell = (record.get(META_PURCHASE_VALUE) or "").strip()
        conversion_value = to_cents(value_cell) if value_cell else None
    else:
        # Lead campaigns report a count of leads and no value.
        conversions = _parse_decimal_count(record.get(META_LEADS))
        conversion_value = None

    impressions = _parse_count(record["impressions"])
    # `clicks` counts every interaction (likes, profile clicks, ...); link clicks are the
    # comparable metric to Google clicks. Meta's own `ctr` column is not used.
    clicks = _parse_count(record["inline_link_clicks"])

    return UnifiedRow(
        platform="meta",
        campaign_id=_require_text(record["campaign_id"], "campaign_id"),
        campaign_name=_require_text(record["campaign_name"], "campaign_name"),
        campaign_type=campaign_type,
        status=_lookup(META_STATUSES, record["effective_status"], "status"),
        date=day,
        spend=to_cents(record["spend"]),
        impressions=impressions,
        clicks=clicks,
        ctr=compute_ctr(clicks, impressions),
        conversions=conversions,
        conversion_value=conversion_value,
        currency=_parse_currency(record["account_currency"]),
    )


def normalize_meta_report(records: Iterable[Mapping[str, str]]) -> NormalizationResult:
    builder = _ResultBuilder("meta")
    # Line 1 of the CSV is the header, so the first record is on line 2.
    for line, record in enumerate(records, start=2):
        if not (record.get("campaign_id") or "").strip():
            builder.issue(
                "summary_row",
                f"line {line}: dropped '{record.get('campaign_name', '')}' row with no "
                "campaign_id (a totals row, not campaign data)",
            )
            continue
        builder.add(f"line {line}", normalize_meta_record, record)
    return builder.result


# --- Shared ------------------------------------------------------------------------------


class _ResultBuilder:
    """Collects rows for one platform, dropping duplicates and recording issues."""

    def __init__(self, platform: Platform):
        self._platform = platform
        self._rows: dict[tuple[str, date], UnifiedRow] = {}
        self._issues: list[DataIssue] = []

    @property
    def result(self) -> NormalizationResult:
        return NormalizationResult(rows=list(self._rows.values()), issues=list(self._issues))

    def issue(self, kind: str, detail: str) -> None:
        self._issues.append(DataIssue(self._platform, kind, detail))

    def add(
        self,
        location: str,
        normalize: Callable[[Any], UnifiedRow],
        record: Any,
    ) -> None:
        try:
            row = normalize(record)
        except RowError as exc:
            self.issue(exc.kind, f"{location}: skipped, {exc}")
            return
        except KeyError as exc:
            self.issue("missing_field", f"{location}: skipped, missing field {exc}")
            return
        except (TypeError, ValueError) as exc:
            self.issue("invalid_value", f"{location}: skipped, {exc}")
            return

        key = (row.campaign_id, row.date)
        existing = self._rows.get(key)
        if existing is None:
            self._rows[key] = row
        elif existing == row:
            self.issue(
                "duplicate_row",
                f"{location}: dropped exact duplicate of campaign {row.campaign_id} on {row.date}",
            )
        else:
            self.issue(
                "conflicting_duplicate",
                f"{location}: campaign {row.campaign_id} on {row.date} appears twice with "
                "different values; kept the first",
            )


def _require_text(value: Any, name: str) -> str:
    text = str(value).strip()
    if not text:
        raise RowError("invalid_value", f"empty {name}")
    return text


def _lookup(mapping: Mapping[str, Any], value: str, what: str) -> Any:
    try:
        return mapping[value]
    except KeyError:
        raise RowError(f"unknown_{what}", f"unknown campaign {what} {value!r}") from None


def _parse_date(value: str) -> date:
    try:
        return date.fromisoformat(value)
    except (TypeError, ValueError):
        raise RowError("invalid_value", f"invalid date {value!r}") from None


def _parse_count(value: Any) -> int:
    """Whole count (impressions, clicks); an empty cell means 0."""
    text = str(value).strip() if value is not None else ""
    if not text:
        return 0
    count = int(text)
    if count < 0:
        raise RowError("invalid_value", f"negative count {value!r}")
    return count


def _parse_decimal_count(value: Any) -> float:
    """Conversions can be fractional (Google attribution); an empty cell means 0."""
    text = str(value).strip() if value is not None else ""
    if not text:
        return 0.0
    count = float(text)
    if count < 0:
        raise RowError("invalid_value", f"negative count {value!r}")
    return count


def _parse_currency(value: Any) -> str:
    code = str(value).strip().upper()
    if len(code) != 3 or not code.isalpha():
        raise RowError("invalid_value", f"invalid currency {value!r}")
    return code
