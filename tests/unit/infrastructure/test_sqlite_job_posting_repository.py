import sqlite3
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path

import pytest

from job_radar_phone.domain.collected_job_posting import AgentDecision, ApplicationStatus
from job_radar_phone.infrastructure.sqlite_job_posting_repository import (
    SqliteJobPostingRepository,
)
from tests.conftest import CURRENT_TIME, JobPostingFactory


@pytest.fixture
def repository() -> Iterator[SqliteJobPostingRepository]:
    in_memory_repository = SqliteJobPostingRepository(":memory:")
    yield in_memory_repository
    in_memory_repository.close()


@pytest.fixture
def repository_made_before_the_agent_api(
    tmp_path: Path,
) -> Iterator[SqliteJobPostingRepository]:
    """A history file with the first schema and one posting seen on 2026-12-17 at 11:00 UTC,
    like the phone had, opened by the current code."""
    database_path = tmp_path / "old_history.sqlite3"
    connection = sqlite3.connect(database_path)
    with connection:
        connection.execute(
            "CREATE TABLE seen_job_postings (unique_key TEXT PRIMARY KEY,"
            " source_site_name TEXT NOT NULL, title TEXT NOT NULL, company_name TEXT NOT NULL,"
            " url TEXT NOT NULL, first_seen_at TEXT NOT NULL DEFAULT (datetime('now')))"
        )
        connection.execute(
            "INSERT INTO seen_job_postings VALUES ('gupy:1', 'gupy', 'Dev Back-end',"
            " 'Old Company', 'https://jobs.example.com/1', '2026-12-17 11:00:00')"
        )
    connection.close()
    migrated_repository = SqliteJobPostingRepository(database_path)
    yield migrated_repository
    migrated_repository.close()


def test_posting_never_remembered_was_not_seen(
    repository: SqliteJobPostingRepository, make_job_posting: JobPostingFactory
) -> None:
    assert not repository.was_already_seen(make_job_posting())


def test_remembered_posting_was_seen(
    repository: SqliteJobPostingRepository, make_job_posting: JobPostingFactory
) -> None:
    repository.remember_as_seen(make_job_posting())

    assert repository.was_already_seen(make_job_posting())


def test_remembering_the_same_posting_twice_does_not_fail(
    repository: SqliteJobPostingRepository, make_job_posting: JobPostingFactory
) -> None:
    repository.remember_as_seen(make_job_posting())
    repository.remember_as_seen(make_job_posting())

    assert repository.was_already_seen(make_job_posting())


def test_remembered_posting_is_collected_as_pending_with_its_details(
    repository: SqliteJobPostingRepository, make_job_posting: JobPostingFactory
) -> None:
    repository.remember_as_seen(make_job_posting())

    collected_job_posting = repository.find_collected_job_posting("example-jobs:1001")

    assert collected_job_posting is not None
    assert collected_job_posting.application_status == ApplicationStatus.PENDING
    assert collected_job_posting.location == "Belo Horizonte, Minas Gerais"
    assert collected_job_posting.published_at == make_job_posting().published_at


def test_unknown_key_finds_no_posting(repository: SqliteJobPostingRepository) -> None:
    assert repository.find_collected_job_posting("example-jobs:missing") is None


def test_recorded_decision_is_stored_with_its_note_and_time(
    repository: SqliteJobPostingRepository, make_job_posting: JobPostingFactory
) -> None:
    repository.remember_as_seen(make_job_posting())

    repository.record_agent_decision(
        "example-jobs:1001", AgentDecision(ApplicationStatus.APPLIED, "sent"), CURRENT_TIME
    )

    collected_job_posting = repository.find_collected_job_posting("example-jobs:1001")
    assert collected_job_posting is not None
    assert collected_job_posting.application_status == ApplicationStatus.APPLIED
    assert collected_job_posting.agent_note == "sent"
    assert collected_job_posting.status_updated_at == CURRENT_TIME


def test_decision_about_an_unknown_key_is_not_recorded(
    repository: SqliteJobPostingRepository,
) -> None:
    was_recorded = repository.record_agent_decision(
        "example-jobs:missing", AgentDecision(ApplicationStatus.SKIPPED), CURRENT_TIME
    )

    assert not was_recorded


def test_list_filters_by_application_status(
    repository: SqliteJobPostingRepository, make_job_posting: JobPostingFactory
) -> None:
    repository.remember_as_seen(make_job_posting(id_on_source_site="1"))
    repository.remember_as_seen(make_job_posting(id_on_source_site="2"))
    repository.record_agent_decision(
        "example-jobs:1", AgentDecision(ApplicationStatus.SKIPPED), CURRENT_TIME
    )

    pending_job_postings = repository.list_collected_job_postings(
        ApplicationStatus.PENDING, collected_since=None
    )

    assert [posting.unique_key for posting in pending_job_postings] == ["example-jobs:2"]


def test_list_keeps_postings_collected_after_a_local_time(
    repository_made_before_the_agent_api: SqliteJobPostingRepository,
) -> None:
    collected_postings = repository_made_before_the_agent_api.list_collected_job_postings(
        None, collected_since=datetime.fromisoformat("2026-12-17T07:59:00-03:00")
    )

    assert [posting.unique_key for posting in collected_postings] == ["gupy:1"]


def test_list_keeps_postings_collected_exactly_at_the_given_time(
    repository_made_before_the_agent_api: SqliteJobPostingRepository,
) -> None:
    collected_postings = repository_made_before_the_agent_api.list_collected_job_postings(
        None, collected_since=datetime.fromisoformat("2026-12-17T08:00:00-03:00")
    )

    assert [posting.unique_key for posting in collected_postings] == ["gupy:1"]


def test_list_leaves_out_postings_collected_before_a_local_time(
    repository_made_before_the_agent_api: SqliteJobPostingRepository,
) -> None:
    collected_postings = repository_made_before_the_agent_api.list_collected_job_postings(
        None, collected_since=datetime.fromisoformat("2026-12-17T08:01:00-03:00")
    )

    assert collected_postings == []


def test_old_database_keeps_its_postings_as_pending(
    repository_made_before_the_agent_api: SqliteJobPostingRepository,
) -> None:
    old_job_posting = repository_made_before_the_agent_api.find_collected_job_posting("gupy:1")

    assert old_job_posting is not None
    assert old_job_posting.application_status == ApplicationStatus.PENDING
    assert old_job_posting.first_seen_at == datetime(2026, 12, 17, 11, 0, tzinfo=UTC)


def test_decision_about_an_applied_posting_is_not_recorded(
    repository: SqliteJobPostingRepository, make_job_posting: JobPostingFactory
) -> None:
    repository.remember_as_seen(make_job_posting())
    repository.record_agent_decision(
        "example-jobs:1001", AgentDecision(ApplicationStatus.APPLIED, "sent"), CURRENT_TIME
    )

    was_recorded = repository.record_agent_decision(
        "example-jobs:1001", AgentDecision(ApplicationStatus.SKIPPED, "changed"), CURRENT_TIME
    )

    applied_job_posting = repository.find_collected_job_posting("example-jobs:1001")
    assert not was_recorded
    assert applied_job_posting is not None
    assert applied_job_posting.agent_note == "sent"
