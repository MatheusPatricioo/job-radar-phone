from datetime import timedelta

import pytest

from job_radar_phone.application.review_collected_job_postings import (
    CollectedJobPostingNotFoundError,
    ReviewCollectedJobPostings,
)
from job_radar_phone.domain.collected_job_posting import (
    AgentDecision,
    ApplicationStatus,
    CollectedJobPosting,
)
from tests.conftest import CURRENT_TIME
from tests.fakes import InMemoryCollectedJobPostingRepository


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
def review(pending_job_posting: CollectedJobPosting) -> ReviewCollectedJobPostings:
    return ReviewCollectedJobPostings(
        InMemoryCollectedJobPostingRepository([pending_job_posting]),
        current_time_provider=lambda: CURRENT_TIME,
    )


def test_get_returns_the_posting_with_that_key(
    review: ReviewCollectedJobPostings, pending_job_posting: CollectedJobPosting
) -> None:
    assert review.get_collected_job_posting("example-jobs:1001") == pending_job_posting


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
