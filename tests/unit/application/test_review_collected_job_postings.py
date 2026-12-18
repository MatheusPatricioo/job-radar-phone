from dataclasses import replace
from datetime import timedelta

import pytest

from job_radar_phone.application.review_collected_job_postings import (
    ApplicationBaseTextNotSetUpError,
    CollectedJobPostingNotFoundError,
    ReviewCollectedJobPostings,
)
from job_radar_phone.domain.collected_job_posting import (
    AgentDecision,
    AlreadyAppliedError,
    ApplicationStatus,
    CollectedJobPosting,
    PossibleDuplicate,
)
from tests.conftest import CURRENT_TIME
from tests.fakes import (
    FixedApplicationBaseTextSource,
    InMemoryCollectedJobPostingRepository,
    RepositoryThatRefusesEveryDecision,
)

APPLICATION_BASE_TEXT = "Hello {company_name}, I am a back-end developer."


@pytest.fixture
def pending_job_posting() -> CollectedJobPosting:
    return CollectedJobPosting(
        unique_key="example-jobs:1001",
        source_site_name="example-jobs",
        title="Desenvolvedor Back-end Pleno",
        company_name="Example Company",
        location="Belo Horizonte, Minas Gerais",
        url="https://jobs.example.com/1001",
        description="Build APIs with Python and SQL.",
        published_at=CURRENT_TIME - timedelta(hours=3),
        first_seen_at=CURRENT_TIME - timedelta(hours=2),
    )


@pytest.fixture
def applied_job_posting(pending_job_posting: CollectedJobPosting) -> CollectedJobPosting:
    """The same job re-posted under another key, already applied to."""
    return replace(
        pending_job_posting,
        unique_key="example-jobs:999",
        title="Desenvolvedor back end - Pleno",
        application_status=ApplicationStatus.APPLIED,
        agent_note="sent the resume",
    )


@pytest.fixture
def repository(
    pending_job_posting: CollectedJobPosting, applied_job_posting: CollectedJobPosting
) -> InMemoryCollectedJobPostingRepository:
    return InMemoryCollectedJobPostingRepository([pending_job_posting, applied_job_posting])


@pytest.fixture
def review(repository: InMemoryCollectedJobPostingRepository) -> ReviewCollectedJobPostings:
    return ReviewCollectedJobPostings(
        repository,
        FixedApplicationBaseTextSource(APPLICATION_BASE_TEXT),
        current_time_provider=lambda: CURRENT_TIME,
    )


@pytest.fixture
def review_without_base_text(
    repository: InMemoryCollectedJobPostingRepository,
) -> ReviewCollectedJobPostings:
    return ReviewCollectedJobPostings(repository, FixedApplicationBaseTextSource(None))


def test_get_returns_the_posting_with_that_key(review: ReviewCollectedJobPostings) -> None:
    assert review.get_collected_job_posting("example-jobs:1001").title == (
        "Desenvolvedor Back-end Pleno"
    )


def test_posting_shows_the_same_job_already_applied_to_under_another_key(
    review: ReviewCollectedJobPostings,
) -> None:
    collected_job_posting = review.get_collected_job_posting("example-jobs:1001")

    assert collected_job_posting.possible_duplicates == [
        PossibleDuplicate("example-jobs:999", ApplicationStatus.APPLIED)
    ]


def test_get_of_an_unknown_key_fails(review: ReviewCollectedJobPostings) -> None:
    with pytest.raises(CollectedJobPostingNotFoundError):
        review.get_collected_job_posting("example-jobs:missing")


def test_recorded_decision_comes_back_with_the_current_time(
    review: ReviewCollectedJobPostings,
) -> None:
    updated_job_posting = review.record_agent_decision(
        "example-jobs:1001", AgentDecision(ApplicationStatus.APPLIED, "sent the resume")
    )

    assert updated_job_posting.application_status == ApplicationStatus.APPLIED
    assert updated_job_posting.agent_note == "sent the resume"
    assert updated_job_posting.status_updated_at == CURRENT_TIME


def test_decision_about_an_unknown_key_fails(review: ReviewCollectedJobPostings) -> None:
    with pytest.raises(CollectedJobPostingNotFoundError):
        review.record_agent_decision(
            "example-jobs:missing", AgentDecision(ApplicationStatus.SKIPPED)
        )


def test_list_by_status_leaves_out_decided_postings(review: ReviewCollectedJobPostings) -> None:
    review.record_agent_decision("example-jobs:1001", AgentDecision(ApplicationStatus.SKIPPED))

    assert review.list_collected_job_postings(ApplicationStatus.PENDING) == []


def test_list_shows_only_pending_postings_by_default(review: ReviewCollectedJobPostings) -> None:
    listed_keys = [posting.unique_key for posting in review.list_collected_job_postings()]

    assert listed_keys == ["example-jobs:1001"]


def test_applying_again_fails_and_changes_nothing(
    review: ReviewCollectedJobPostings,
    repository: InMemoryCollectedJobPostingRepository,
    applied_job_posting: CollectedJobPosting,
) -> None:
    with pytest.raises(AlreadyAppliedError):
        review.record_agent_decision(
            "example-jobs:999", AgentDecision(ApplicationStatus.APPLIED, "again")
        )

    assert repository.collected_job_postings_by_key["example-jobs:999"] == applied_job_posting


def test_agent_brief_brings_the_posting_and_the_base_text(
    review: ReviewCollectedJobPostings,
) -> None:
    agent_brief = review.get_agent_brief("example-jobs:1001")

    assert agent_brief.collected_job_posting.unique_key == "example-jobs:1001"
    assert agent_brief.application_text == "Hello Example Company, I am a back-end developer."


def test_base_text_not_written_yet_fails(
    review_without_base_text: ReviewCollectedJobPostings,
) -> None:
    with pytest.raises(ApplicationBaseTextNotSetUpError):
        review_without_base_text.get_application_base_text()


def test_decision_refused_by_the_repository_is_reported_as_already_applied(
    pending_job_posting: CollectedJobPosting,
) -> None:
    """Another run applied between the check and the write: the repository's guard wins."""
    review = ReviewCollectedJobPostings(
        RepositoryThatRefusesEveryDecision([pending_job_posting]),
        FixedApplicationBaseTextSource(APPLICATION_BASE_TEXT),
    )

    with pytest.raises(AlreadyAppliedError):
        review.record_agent_decision("example-jobs:1001", AgentDecision(ApplicationStatus.APPLIED))
