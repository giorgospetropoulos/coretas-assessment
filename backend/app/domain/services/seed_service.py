"""Load the provided data files into the database in the unified schema."""

import csv
import json
import logging
from collections import Counter
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

from app.domain.services.normalization import (
    DataIssue,
    normalize_google_report,
    normalize_meta_report,
)
from app.repositories.metrics_repository import MetricsRepository

GOOGLE_FILE = "google_ads_campaigns.json"
META_FILE = "meta_ads_insights.csv"

logger = logging.getLogger(__name__)


class SeedError(RuntimeError):
    """A data file is missing or can't be read."""


@dataclass(frozen=True)
class SeedReport:
    rows_by_platform: dict[str, int]
    issues: list[DataIssue]
    first_date: date | None  # None when no rows were loaded
    last_date: date | None

    @property
    def total_rows(self) -> int:
        return sum(self.rows_by_platform.values())


def seed(data_dir: Path, repository: MetricsRepository) -> SeedReport:
    """Read both files, normalize them and store the rows. Expects an empty table."""
    google = normalize_google_report(_read_json(data_dir / GOOGLE_FILE))
    meta = normalize_meta_report(_read_csv(data_dir / META_FILE))

    rows = google.rows + meta.rows
    repository.add_all(rows)

    dates = [row.date for row in rows]
    report = SeedReport(
        rows_by_platform=dict(Counter(row.platform for row in rows)),
        issues=google.issues + meta.issues,
        first_date=min(dates, default=None),
        last_date=max(dates, default=None),
    )
    _log(report)
    return report


def _read_json(path: Path) -> Any:
    try:
        with path.open(encoding="utf-8") as file:
            return json.load(file)
    except FileNotFoundError:
        raise SeedError(f"Data file not found: {path} (check DATA_DIR in backend/.env)") from None
    except json.JSONDecodeError as exc:
        raise SeedError(f"Invalid JSON in {path}: {exc}") from None


def _read_csv(path: Path) -> list[dict[str, str]]:
    try:
        # utf-8-sig: tolerate a byte-order mark, which spreadsheet exports often add.
        with path.open(encoding="utf-8-sig", newline="") as file:
            return list(csv.DictReader(file))
    except FileNotFoundError:
        raise SeedError(f"Data file not found: {path} (check DATA_DIR in backend/.env)") from None


def _log(report: SeedReport) -> None:
    per_platform = ", ".join(f"{p}: {n}" for p, n in sorted(report.rows_by_platform.items()))
    logger.info(
        "Seeded %d rows (%s); %d data issue(s)",
        report.total_rows,
        per_platform,
        len(report.issues),
    )
    for issue in report.issues:
        logger.info("Data issue [%s/%s] %s", issue.platform, issue.kind, issue.detail)
