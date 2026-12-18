from datetime import timedelta

import pytest

from job_radar_phone.application.collect_new_job_postings import CollectNewJobPostings
from job_radar_phone.domain.job_filter_rules import JobFilterRules
from job_radar_phone.domain.job_posting import JobPosting
from tests.conftest import CURRENT_TIME, JobPostingFactory
from tests.fakes import (
    FailingJobPostingNotifier,
    FakeJobSiteCollector,
    InMemorySeenJobPostingRepository,
    RecordingJobPostingNotifier,
    UnavailableJobSiteCollector,
)

RULES_THAT_DROP_SUPPORT_POSTINGS = JobFilterRules(
    cities_accepted_for_on_site_or_hybrid_work=("Belo Horizonte",),
    maximum_posting_age=timedelta(hours=72),
    title_words_that_exclude_the_posting=("suporte",),
)


@pytest.fixture
def back_end_posting(make_job_posting: JobPostingFactory) -> JobPosting:
    return make_job_posting(id_on_source_site="back-end-1")


@pytest.fixture
def support_posting(make_job_posting: JobPostingFactory) -> JobPosting:
    return make_job_posting(id_on_source_site="support-1", title="Analista de Suporte")


@pytest.fixture
def seen_job_posting_repository() -> InMemorySeenJobPostingRepository:
    return InMemorySeenJobPostingRepository()


@pytest.fixture
def job_posting_notifier() -> RecordingJobPostingNotifier:
    return RecordingJobPostingNotifier()


def build_use_case(
    job_postings_listed_on_site: list[JobPosting],
    seen_job_posting_repository: InMemorySeenJobPostingRepository,
    job_posting_notifier: RecordingJobPostingNotifier,
) -> CollectNewJobPostings:
    return CollectNewJobPostings(
        job_site_collectors=[FakeJobSiteCollector("example-jobs", job_postings_listed_on_site)],
        job_filter_rules=RULES_THAT_DROP_SUPPORT_POSTINGS,
        seen_job_posting_repository=seen_job_posting_repository,
        job_posting_notifier=job_posting_notifier,
        current_time_provider=lambda: CURRENT_TIME,
    )


def test_new_matching_posting_is_notified(
    back_end_posting: JobPosting,
    seen_job_posting_repository: InMemorySeenJobPostingRepository,
    job_posting_notifier: RecordingJobPostingNotifier,
) -> None:
    build_use_case([back_end_posting], seen_job_posting_repository, job_posting_notifier).run()

    assert job_posting_notifier.notified_job_postings == [back_end_posting]


def test_posting_rejected_by_the_filter_rules_is_not_notified(
    support_posting: JobPosting,
    seen_job_posting_repository: InMemorySeenJobPostingRepository,
    job_posting_notifier: RecordingJobPostingNotifier,
) -> None:
    build_use_case([support_posting], seen_job_posting_repository, job_posting_notifier).run()

    assert job_posting_notifier.notified_job_postings == []


def test_posting_seen_in_an_earlier_run_is_not_notified_again(
    back_end_posting: JobPosting,
    seen_job_posting_repository: InMemorySeenJobPostingRepository,
    job_posting_notifier: RecordingJobPostingNotifier,
) -> None:
    use_case = build_use_case([back_end_posting], seen_job_posting_repository, job_posting_notifier)
    use_case.run()

    second_run_report = use_case.run()

    assert second_run_report.new_matching_job_postings == []


def test_unavailable_site_is_reported_and_the_other_sites_are_still_collected(
    back_end_posting: JobPosting,
    seen_job_posting_repository: InMemorySeenJobPostingRepository,
    job_posting_notifier: RecordingJobPostingNotifier,
) -> None:
    use_case = CollectNewJobPostings(
        job_site_collectors=[
            UnavailableJobSiteCollector(),
            FakeJobSiteCollector("example-jobs", [back_end_posting]),
        ],
        job_filter_rules=RULES_THAT_DROP_SUPPORT_POSTINGS,
        seen_job_posting_repository=seen_job_posting_repository,
        job_posting_notifier=job_posting_notifier,
        current_time_provider=lambda: CURRENT_TIME,
    )

    report = use_case.run()

    assert report.unavailable_job_site_names == ["unavailable-jobs"]
    assert report.new_matching_job_postings == [back_end_posting]


def test_posting_found_by_two_search_terms_is_notified_once(
    back_end_posting: JobPosting,
    seen_job_posting_repository: InMemorySeenJobPostingRepository,
    job_posting_notifier: RecordingJobPostingNotifier,
) -> None:
    use_case = CollectNewJobPostings(
        job_site_collectors=[
            FakeJobSiteCollector("search for back-end pleno", [back_end_posting]),
            FakeJobSiteCollector("search for back-end", [back_end_posting]),
        ],
        job_filter_rules=RULES_THAT_DROP_SUPPORT_POSTINGS,
        seen_job_posting_repository=seen_job_posting_repository,
        job_posting_notifier=job_posting_notifier,
        current_time_provider=lambda: CURRENT_TIME,
    )

    use_case.run()

    assert job_posting_notifier.notified_job_postings == [back_end_posting]


def test_posting_not_delivered_is_not_remembered_so_the_next_run_retries_it(
    back_end_posting: JobPosting,
    seen_job_posting_repository: InMemorySeenJobPostingRepository,
) -> None:
    use_case = CollectNewJobPostings(
        job_site_collectors=[FakeJobSiteCollector("example-jobs", [back_end_posting])],
        job_filter_rules=RULES_THAT_DROP_SUPPORT_POSTINGS,
        seen_job_posting_repository=seen_job_posting_repository,
        job_posting_notifier=FailingJobPostingNotifier(),
        current_time_provider=lambda: CURRENT_TIME,
    )

    report = use_case.run()

    assert report.job_postings_not_delivered == [back_end_posting]
    assert not seen_job_posting_repository.was_already_seen(back_end_posting)
