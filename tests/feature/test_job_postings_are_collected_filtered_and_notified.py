"""The full flow with the real settings file, the real filter rules and the real SQLite
repository (in memory): only fakes for the job site and the chat."""

from collections.abc import Iterator
from datetime import timedelta

import pytest

from job_radar_phone.application.collect_new_job_postings import CollectNewJobPostings
from job_radar_phone.infrastructure.job_collection_settings_file import (
    read_job_collection_settings,
)
from job_radar_phone.infrastructure.sqlite_seen_job_posting_repository import (
    SqliteSeenJobPostingRepository,
)
from tests.conftest import CURRENT_TIME, JobPostingFactory
from tests.fakes import FakeJobSiteCollector, RecordingJobPostingNotifier


@pytest.fixture
def sqlite_repository() -> Iterator[SqliteSeenJobPostingRepository]:
    in_memory_repository = SqliteSeenJobPostingRepository(":memory:")
    yield in_memory_repository
    in_memory_repository.close()


def test_only_new_postings_that_pass_the_configured_filters_reach_the_owner(
    sqlite_repository: SqliteSeenJobPostingRepository, make_job_posting: JobPostingFactory
) -> None:
    posting_in_belo_horizonte = make_job_posting(id_on_source_site="1")
    remote_posting = make_job_posting(id_on_source_site="2", is_remote=True, city="Recife")
    on_site_posting_in_sao_paulo = make_job_posting(id_on_source_site="3", city="São Paulo")
    senior_posting = make_job_posting(id_on_source_site="4", title="Desenvolvedor Sênior")
    week_old_posting = make_job_posting(
        id_on_source_site="5", published_at=CURRENT_TIME - timedelta(days=7)
    )
    notifier = RecordingJobPostingNotifier()
    use_case = CollectNewJobPostings(
        job_site_collectors=[
            FakeJobSiteCollector(
                "example-jobs",
                [
                    posting_in_belo_horizonte,
                    remote_posting,
                    on_site_posting_in_sao_paulo,
                    senior_posting,
                    week_old_posting,
                ],
            )
        ],
        job_filter_rules=read_job_collection_settings().job_filter_rules,
        seen_job_posting_repository=sqlite_repository,
        job_posting_notifier=notifier,
        current_time_provider=lambda: CURRENT_TIME,
    )

    use_case.run()
    use_case.run()

    assert notifier.notified_job_postings == [posting_in_belo_horizonte, remote_posting]
