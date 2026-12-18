import pytest

from job_radar_phone.application.collect_new_job_postings import CollectNewJobPostings
from job_radar_phone.domain.job_filter_rules import JobFilterRules
from job_radar_phone.domain.job_posting import JobPosting
from tests.conftest import JobPostingFactory
from tests.fakes import (
    FakeJobSiteCollector,
    InMemorySeenJobPostingRepository,
    RecordingJobPostingNotifier,
    UnavailableJobSiteCollector,
)

PYTHON_ONLY_RULES = JobFilterRules(keywords_of_which_one_is_required=("python",))


@pytest.fixture
def python_posting(make_job_posting: JobPostingFactory) -> JobPosting:
    return make_job_posting(id_on_source_site="python-1")


@pytest.fixture
def php_posting(make_job_posting: JobPostingFactory) -> JobPosting:
    return make_job_posting(
        id_on_source_site="php-1", title="PHP Developer", description="Laravel and MySQL."
    )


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
        job_filter_rules=PYTHON_ONLY_RULES,
        seen_job_posting_repository=seen_job_posting_repository,
        job_posting_notifier=job_posting_notifier,
    )


def test_new_matching_posting_is_notified(
    python_posting: JobPosting,
    seen_job_posting_repository: InMemorySeenJobPostingRepository,
    job_posting_notifier: RecordingJobPostingNotifier,
) -> None:
    build_use_case([python_posting], seen_job_posting_repository, job_posting_notifier).run()

    assert job_posting_notifier.notified_job_postings == [python_posting]


def test_posting_rejected_by_the_filter_rules_is_not_notified(
    php_posting: JobPosting,
    seen_job_posting_repository: InMemorySeenJobPostingRepository,
    job_posting_notifier: RecordingJobPostingNotifier,
) -> None:
    build_use_case([php_posting], seen_job_posting_repository, job_posting_notifier).run()

    assert job_posting_notifier.notified_job_postings == []


def test_posting_seen_in_an_earlier_run_is_not_notified_again(
    python_posting: JobPosting,
    seen_job_posting_repository: InMemorySeenJobPostingRepository,
    job_posting_notifier: RecordingJobPostingNotifier,
) -> None:
    use_case = build_use_case([python_posting], seen_job_posting_repository, job_posting_notifier)
    use_case.run()

    second_run_report = use_case.run()

    assert second_run_report.new_matching_job_postings == []


def test_unavailable_site_is_reported_and_the_other_sites_are_still_collected(
    python_posting: JobPosting,
    seen_job_posting_repository: InMemorySeenJobPostingRepository,
    job_posting_notifier: RecordingJobPostingNotifier,
) -> None:
    use_case = CollectNewJobPostings(
        job_site_collectors=[
            UnavailableJobSiteCollector(),
            FakeJobSiteCollector("example-jobs", [python_posting]),
        ],
        job_filter_rules=PYTHON_ONLY_RULES,
        seen_job_posting_repository=seen_job_posting_repository,
        job_posting_notifier=job_posting_notifier,
    )

    report = use_case.run()

    assert report.unavailable_job_site_names == ["unavailable-jobs"]
    assert report.new_matching_job_postings == [python_posting]
