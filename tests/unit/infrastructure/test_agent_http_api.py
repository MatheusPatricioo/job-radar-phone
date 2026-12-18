"""Runs the real HTTP server on a free local port, over an in-memory SQLite history."""

from collections.abc import Iterator
from http import HTTPStatus

import pytest

from job_radar_phone.application.review_collected_job_postings import ReviewCollectedJobPostings
from job_radar_phone.domain.collected_job_posting import AgentDecision, ApplicationStatus
from job_radar_phone.infrastructure.agent_http_api import (
    MAXIMUM_REQUEST_BODY_BYTES,
    build_agent_http_server,
)
from job_radar_phone.infrastructure.sqlite_job_posting_repository import (
    SqliteJobPostingRepository,
)
from tests.agent_api_client import running_agent_api, send_request
from tests.conftest import CURRENT_TIME, JobPostingFactory
from tests.fakes import FixedApplicationBaseTextSource

APPLICATION_BASE_TEXT = "Hello {company_name}, I am a back-end developer."


@pytest.fixture
def job_posting_repository(
    make_job_posting: JobPostingFactory,
) -> Iterator[SqliteJobPostingRepository]:
    """example-jobs:1001 pending, and the same job re-posted as example-jobs:999, already
    applied to."""
    in_memory_repository = SqliteJobPostingRepository(":memory:")
    in_memory_repository.remember_as_seen(make_job_posting())
    in_memory_repository.remember_as_seen(make_job_posting(id_on_source_site="999"))
    in_memory_repository.record_agent_decision(
        "example-jobs:999", AgentDecision(ApplicationStatus.APPLIED, "sent"), CURRENT_TIME
    )
    yield in_memory_repository
    in_memory_repository.close()


def review_with_base_text(
    job_posting_repository: SqliteJobPostingRepository, application_base_text: str
) -> ReviewCollectedJobPostings:
    return ReviewCollectedJobPostings(
        job_posting_repository,
        FixedApplicationBaseTextSource(application_base_text),
        lambda: CURRENT_TIME,
    )


@pytest.fixture
def agent_api_address(job_posting_repository: SqliteJobPostingRepository) -> Iterator[str]:
    with running_agent_api(
        review_with_base_text(job_posting_repository, APPLICATION_BASE_TEXT)
    ) as agent_api_address:
        yield agent_api_address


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


def test_decision_with_a_note_that_is_not_text_is_a_bad_request(agent_api_address: str) -> None:
    http_status, _ = send_request(
        f"{agent_api_address}/job-postings/example-jobs:1001/decision",
        {"status": "applied", "note": 5},
    )

    assert http_status == HTTPStatus.BAD_REQUEST


def test_decision_body_over_the_size_limit_is_refused(agent_api_address: str) -> None:
    http_status, _ = send_request(
        f"{agent_api_address}/job-postings/example-jobs:1001/decision",
        {"status": "applied", "note": "x" * MAXIMUM_REQUEST_BODY_BYTES},
    )

    assert http_status == HTTPStatus.REQUEST_ENTITY_TOO_LARGE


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


def test_brief_with_a_placeholder_the_posting_cannot_fill_is_unprocessable(
    job_posting_repository: SqliteJobPostingRepository,
) -> None:
    review = review_with_base_text(job_posting_repository, "Hello {recruiter_name}")

    with running_agent_api(review) as agent_api_address:
        http_status, _ = send_request(
            f"{agent_api_address}/job-postings/example-jobs:1001/agent-brief"
        )

    assert http_status == HTTPStatus.UNPROCESSABLE_ENTITY


def test_server_without_an_api_key_is_refused(
    job_posting_repository: SqliteJobPostingRepository,
) -> None:
    with pytest.raises(ValueError):
        build_agent_http_server(
            review_with_base_text(job_posting_repository, APPLICATION_BASE_TEXT), "", port=0
        )
