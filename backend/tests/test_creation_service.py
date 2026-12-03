import logging
import re
from datetime import date

import pytest

from app.domain.services import creation_service
from app.domain.services.creation_service import create_campaigns, failure_targets
from app.domain.services.mapping.google_mapper import map_to_google
from app.domain.services.mapping.meta_mapper import map_to_meta
from app.repositories.db import create_db_engine, create_session_factory, reset_database
from app.repositories.metrics_repository import MetricsRepository
from tests.factories import media_plan

TODAY = date(2026, 12, 2)
NONE = frozenset()


@pytest.fixture
def repository(tmp_path):
    engine = create_db_engine(f"sqlite:///{tmp_path / 'create.db'}")
    reset_database(engine)
    with create_session_factory(engine)() as session:
        yield MetricsRepository(session)
    engine.dispose()


def stored(repository):
    return {row.platform: row for row in repository.fetch_latest_per_campaign()}


def test_both_campaigns_are_created_and_stored_with_zero_metrics(repository):
    plan = media_plan()

    result = create_campaigns(plan, repository, NONE, TODAY)

    assert (result.google.status, result.meta.status) == ("created", "created")
    assert re.fullmatch(r"google-[0-9a-f]{10}", result.google.campaign_id)
    assert re.fullmatch(r"meta-[0-9a-f]{10}", result.meta.campaign_id)
    assert result.google.request_body == map_to_google(plan)
    assert result.meta.request_body == map_to_meta(plan)
    assert result.google.error is None

    rows = stored(repository)
    assert rows["google"].campaign_id == result.google.campaign_id
    assert (rows["google"].campaign_type, rows["meta"].campaign_type) == ("pmax", "sales")
    for row in rows.values():
        assert row.status == "created"
        assert row.date == TODAY
        assert row.campaign_name == "Coretas | Sales | Running Shoes, Sports Bags | GR"
        assert (row.spend, row.impressions, row.clicks, row.ctr, row.conversions) == (
            0,
            0,
            0,
            0.0,
            0.0,
        )
        assert row.conversion_value is None
        assert row.currency == "EUR"


def test_leads_campaign_on_meta_has_the_leads_type(repository):
    create_campaigns(media_plan(objective="leads"), repository, NONE, TODAY)
    assert stored(repository)["meta"].campaign_type == "leads"


def test_google_failing_does_not_block_meta(repository):
    result = create_campaigns(media_plan(), repository, frozenset({"google"}), TODAY)

    assert result.google.status == "failed"
    assert result.google.error == "Simulated Google failure"
    assert re.fullmatch(r"failed-google-[0-9a-f]{10}", result.google.campaign_id)
    assert result.google.request_body is not None  # mapped, then the submit failed
    assert result.meta.status == "created"

    rows = stored(repository)
    assert (rows["google"].status, rows["meta"].status) == ("failed", "created")


def test_both_platforms_can_fail(repository):
    result = create_campaigns(media_plan(), repository, frozenset({"google", "meta"}), TODAY)

    assert (result.google.status, result.meta.status) == ("failed", "failed")
    assert {row.status for row in stored(repository).values()} == {"failed"}


def test_an_unexpected_error_on_one_platform_is_isolated_and_not_shown(
    repository, monkeypatch, caplog
):
    def broken_mapper(plan):
        raise ValueError("mapper bug")

    monkeypatch.setitem(creation_service.MAPPERS, "meta", broken_mapper)

    result = create_campaigns(media_plan(), repository, NONE, TODAY)

    assert result.google.status == "created"
    # The user gets a generic message; the details are only in the server log.
    assert (result.meta.status, result.meta.error) == (
        "failed",
        "Unexpected error while creating the campaign",
    )
    assert result.meta.request_body is None
    assert "Meta campaign creation failed unexpectedly" in caplog.text
    assert "ValueError: mapper bug" in caplog.text  # with the traceback


def test_request_bodies_are_logged(repository, caplog):
    with caplog.at_level(logging.INFO, logger="app.domain.services.creation_service"):
        create_campaigns(media_plan(), repository, NONE, TODAY)

    assert 'Google create request: {"customerId"' in caplog.text
    assert '"amountMicros": "60000000"' in caplog.text
    assert "Meta create request:" in caplog.text
    assert '"daily_budget": 4000' in caplog.text


@pytest.mark.parametrize(
    ("setting", "expected"),
    [
        ("none", set()),
        ("google", {"google"}),
        ("meta", {"meta"}),
        ("both", {"google", "meta"}),
    ],
)
def test_failure_targets(setting, expected):
    assert failure_targets(setting) == expected


class FailingForGoogle:
    """A repository whose save fails for Google's campaign only."""

    def __init__(self, inner):
        self.inner = inner

    def add_all(self, rows):
        if rows[0].platform == "google":
            raise RuntimeError("database is locked")
        self.inner.add_all(rows)


def test_a_database_error_on_one_platform_does_not_block_the_other(repository, caplog):
    result = create_campaigns(media_plan(), FailingForGoogle(repository), NONE, TODAY)

    assert (result.google.status, result.google.error) == ("failed", "Could not save the campaign")
    assert result.google.campaign_id.startswith("google-")  # it was submitted, then not saved
    assert result.google.request_body is not None
    assert result.meta.status == "created"
    assert set(stored(repository)) == {"meta"}  # Meta was still created and stored
    assert "Google campaign google-" in caplog.text
    assert "could not be saved" in caplog.text
    assert "RuntimeError: database is locked" in caplog.text
