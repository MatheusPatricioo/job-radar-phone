"""The full flow with the real filter rules and the real SQLite repository (in memory):
only fakes for the job site and the chat."""

from collections.abc import Iterator

import pytest

from job_radar_phone.application.collect_new_job_postings import CollectNewJobPostings
from job_radar_phone.domain.job_filter_rules import JobFilterRules
from job_radar_phone.infrastructure.sqlite_seen_job_posting_repository import (
    SqliteSeenJobPostingRepository,
)
from tests.conftest import JobPostingFactory
from tests.fakes import FakeJobSiteCollector, RecordingJobPostingNotifier


@pytest.fixture
def sqlite_repository() -> Iterator[SqliteSeenJobPostingRepository]:
    in_memory_repository = SqliteSeenJobPostingRepository(":memory:")
    yield in_memory_repository
    in_memory_repository.close()


def test_only_new_remote_python_postings_reach_the_owner_across_two_runs(
    sqlite_repository: SqliteSeenJobPostingRepository, make_job_posting: JobPostingFactory
) -> None:
    remote_python_posting = make_job_posting(id_on_source_site="1")
    on_site_python_posting = make_job_posting(id_on_source_site="2", is_remote=False)
    senior_python_posting = make_job_posting(id_on_source_site="3", title="Senior Python Developer")
    notifier = RecordingJobPostingNotifier()
    use_case = CollectNewJobPostings(
        job_site_collectors=[
            FakeJobSiteCollector(
                "example-jobs",
                [remote_python_posting, on_site_python_posting, senior_python_posting],
            )
        ],
        job_filter_rules=JobFilterRules(
            keywords_of_which_one_is_required=("python",),
            keywords_that_exclude_the_posting=("senior",),
            accepts_only_remote_postings=True,
        ),
        seen_job_posting_repository=sqlite_repository,
        job_posting_notifier=notifier,
    )

    use_case.run()
    use_case.run()

    assert notifier.notified_job_postings == [remote_python_posting]
