"""Runs the real HTTP server on a free local port, over an in-memory SQLite history."""

from collections.abc import Iterator
from http import HTTPStatus

import pytest

from job_radar_phone.application.review_collected_job_postings import ReviewCollectedJobPostings
from job_radar_phone.domain.collected_job_posting import AgentDecision, ApplicationStatus
from job_radar_phone.infrastructure.sqlite_job_posting_repository import (
    SqliteJobPostingRepository,
)
from tests.agent_api_client import running_agent_api, send_request
from tests.conftest import CURRENT_TIME, JobPostingFactory
from tests.fakes import FixedApplicationBaseTextSource

APPLICATION_BASE_TEXT = "Hello {company_name}, I am a back-end developer."


@pytest.fixture
def agent_api_address(make_job_posting: JobPostingFactory) -> Iterator[str]:
    """Behind a running server: example-jobs:1001 pending, and the same job re-posted as
    example-jobs:999, already applied to."""
    job_posting_repository = SqliteJobPostingRepository(":memory:")
    job_posting_repository.remember_as_seen(make_job_posting())
    job_posting_repository.remember_as_seen(make_job_posting(id_on_source_site="999"))
    job_posting_repository.record_agent_decision(
        "example-jobs:999", AgentDecision(ApplicationStatus.APPLIED, "sent"), CURRENT_TIME
    )
    review = ReviewCollectedJobPostings(
        job_posting_repository,
        FixedApplicationBaseTextSource(APPLICATION_BASE_TEXT),
        lambda: CURRENT_TIME,
    )
    with running_agent_api(review) as agent_api_address:
        yield agent_api_address
    job_posting_repository.close()


def test_request_without_the_right_key_is_refused(agent_api_address: str) -> None:
    http_status, _ = send_request(f"{agent_api_address}/job-postings", agent_api_key="wrong")

    assert http_status == HTTPStatus.UNAUTHORIZED


def test_list_with_every_status_includes_applied_postings(agent_api_address: str) -> None:
    _, response_fields = send_request(f"{agent_api_address}/job-postings?status=all")

    assert [posting["unique_key"] for posting in response_fields["job_postings"]] == [
        "example-jobs:1001",
        "example-jobs:999",
    ]


def test_list_returns_pending_postings_without_descriptions(agent_api_address: str) -> None:
    http_status, response_fields = send_request(f"{agent_api_address}/job-postings")

    assert http_status == HTTPStatus.OK
    assert [posting["unique_key"] for posting in response_fields["job_postings"]] == [
        "example-jobs:1001"
    ]
    assert "description" not in response_fields["job_postings"][0]


def test_list_with_an_unknown_status_is_a_bad_request(agent_api_address: str) -> None:
    http_status, _ = send_request(f"{agent_api_address}/job-postings?status=maybe")

    assert http_status == HTTPStatus.BAD_REQUEST


def test_get_returns_the_posting_with_its_description(agent_api_address: str) -> None:
    http_status, response_fields = send_request(
        f"{agent_api_address}/job-postings/example-jobs:1001"
    )

    assert http_status == HTTPStatus.OK
    assert response_fields["description"] == "Build APIs with Python and SQL."
    assert response_fields["application_status"] == "pending"


def test_get_of_an_unknown_posting_is_not_found(agent_api_address: str) -> None:
    http_status, _ = send_request(f"{agent_api_address}/job-postings/example-jobs:missing")

    assert http_status == HTTPStatus.NOT_FOUND


def test_decision_is_recorded_and_returned(agent_api_address: str) -> None:
    http_status, response_fields = send_request(
        f"{agent_api_address}/job-postings/example-jobs:1001/decision",
        {"status": "applied", "note": "sent the resume"},
    )

    assert http_status == HTTPStatus.OK
    assert response_fields["application_status"] == "applied"
    assert response_fields["status_updated_at"] == CURRENT_TIME.isoformat()


def test_decision_without_a_status_is_a_bad_request(agent_api_address: str) -> None:
    http_status, _ = send_request(
        f"{agent_api_address}/job-postings/example-jobs:1001/decision", {"note": "no status"}
    )

    assert http_status == HTTPStatus.BAD_REQUEST


def test_applying_again_is_a_conflict(agent_api_address: str) -> None:
    http_status, _ = send_request(
        f"{agent_api_address}/job-postings/example-jobs:999/decision", {"status": "applied"}
    )

    assert http_status == HTTPStatus.CONFLICT


def test_agent_brief_has_the_base_text_and_the_applied_duplicate(agent_api_address: str) -> None:
    http_status, response_fields = send_request(
        f"{agent_api_address}/job-postings/example-jobs:1001/agent-brief"
    )

    assert http_status == HTTPStatus.OK
    assert response_fields["application_text"] == (
        "Hello Example Company, I am a back-end developer."
    )
    assert response_fields["possible_duplicates"] == [
        {"unique_key": "example-jobs:999", "application_status": "applied"}
    ]


def test_base_text_is_served(agent_api_address: str) -> None:
    _, response_fields = send_request(f"{agent_api_address}/application-base-text")

    assert response_fields == {"application_base_text": APPLICATION_BASE_TEXT}
