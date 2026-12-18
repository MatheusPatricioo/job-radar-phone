"""Runs the real HTTP server on a free local port, over an in-memory SQLite history."""

import json
import threading
from collections.abc import Iterator
from http import HTTPStatus
from typing import Any
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import pytest

from job_radar_phone.application.review_collected_job_postings import ReviewCollectedJobPostings
from job_radar_phone.infrastructure.agent_http_api import build_agent_http_server
from job_radar_phone.infrastructure.sqlite_job_posting_repository import (
    SqliteJobPostingRepository,
)
from tests.conftest import CURRENT_TIME, JobPostingFactory

TEST_AGENT_API_KEY = "test-agent-api-key"


@pytest.fixture
def agent_api_address(make_job_posting: JobPostingFactory) -> Iterator[str]:
    """One pending posting, example-jobs:1001, behind a running server."""
    job_posting_repository = SqliteJobPostingRepository(":memory:")
    job_posting_repository.remember_as_seen(make_job_posting())
    agent_http_server = build_agent_http_server(
        ReviewCollectedJobPostings(job_posting_repository, lambda: CURRENT_TIME),
        TEST_AGENT_API_KEY,
        port=0,
    )
    server_thread = threading.Thread(target=agent_http_server.serve_forever, daemon=True)
    server_thread.start()
    yield f"http://127.0.0.1:{agent_http_server.server_address[1]}"
    agent_http_server.shutdown()
    agent_http_server.server_close()
    job_posting_repository.close()


def send_request(
    url: str, json_body: Any = None, agent_api_key: str = TEST_AGENT_API_KEY
) -> tuple[int, Any]:
    request = Request(
        url,
        data=None if json_body is None else json.dumps(json_body).encode(),
        headers={"Authorization": f"Bearer {agent_api_key}"},
    )
    try:
        with urlopen(request, timeout=5) as response:
            return response.status, json.load(response)
    except HTTPError as error_response:
        return error_response.code, json.load(error_response)


def test_request_without_the_right_key_is_refused(agent_api_address: str) -> None:
    http_status, _ = send_request(f"{agent_api_address}/job-postings", agent_api_key="wrong")

    assert http_status == HTTPStatus.UNAUTHORIZED


def test_list_returns_postings_without_descriptions(agent_api_address: str) -> None:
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
