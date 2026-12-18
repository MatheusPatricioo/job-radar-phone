from collections.abc import Iterator

import pytest

from job_radar_phone.infrastructure.sqlite_seen_job_posting_repository import (
    SqliteSeenJobPostingRepository,
)
from tests.conftest import JobPostingFactory


@pytest.fixture
def repository() -> Iterator[SqliteSeenJobPostingRepository]:
    in_memory_repository = SqliteSeenJobPostingRepository(":memory:")
    yield in_memory_repository
    in_memory_repository.close()


def test_posting_never_remembered_was_not_seen(
    repository: SqliteSeenJobPostingRepository, make_job_posting: JobPostingFactory
) -> None:
    assert not repository.was_already_seen(make_job_posting())


def test_remembered_posting_was_seen(
    repository: SqliteSeenJobPostingRepository, make_job_posting: JobPostingFactory
) -> None:
    repository.remember_as_seen(make_job_posting())

    assert repository.was_already_seen(make_job_posting())


def test_remembering_the_same_posting_twice_does_not_fail(
    repository: SqliteSeenJobPostingRepository, make_job_posting: JobPostingFactory
) -> None:
    repository.remember_as_seen(make_job_posting())
    repository.remember_as_seen(make_job_posting())

    assert repository.was_already_seen(make_job_posting())
