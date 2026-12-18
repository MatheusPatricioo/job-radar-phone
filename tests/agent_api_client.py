"""Runs the real agent API on a free local port and calls it like an agent would."""

import json
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from job_radar_phone.application.review_collected_job_postings import ReviewCollectedJobPostings
from job_radar_phone.infrastructure.agent_http_api import build_agent_http_server

TEST_AGENT_API_KEY = "test-agent-api-key"


@contextmanager
def running_agent_api(review_collected_job_postings: ReviewCollectedJobPostings) -> Iterator[str]:
    """Yields the server's address, like http://127.0.0.1:54321."""
    agent_http_server = build_agent_http_server(
        review_collected_job_postings, TEST_AGENT_API_KEY, port=0
    )
    server_thread = threading.Thread(target=agent_http_server.serve_forever, daemon=True)
    server_thread.start()
    try:
        yield f"http://127.0.0.1:{agent_http_server.server_address[1]}"
    finally:
        agent_http_server.shutdown()
        agent_http_server.server_close()


def send_request(
    url: str, json_body: Any = None, agent_api_key: str = TEST_AGENT_API_KEY
) -> tuple[int, Any]:
    """POSTs json_body when given, GETs otherwise; returns the status and the JSON answer."""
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
