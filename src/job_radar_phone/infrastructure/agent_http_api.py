"""The HTTP API the owner's AI agent uses, whichever agent he picks. Standard library only.

    GET  /job-postings?status=pending&collected_since=2026-12-18T00:00:00-03:00
    GET  /job-postings/{unique_key}
    GET  /job-postings/{unique_key}/agent-brief
    POST /job-postings/{unique_key}/decision   {"status": "applied", "note": "..."}
    GET  /application-base-text

Every request needs "Authorization: Bearer <agent API key>". The server listens on
127.0.0.1 only: the agent reaches it through an SSH tunnel, never over the network."""

import hmac
import json
from collections.abc import Callable
from datetime import datetime
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import Any
from urllib.parse import SplitResult, parse_qs, unquote, urlsplit

from job_radar_phone.application.review_collected_job_postings import (
    ApplicationBaseTextNotSetUpError,
    CollectedJobPostingNotFoundError,
    ReviewCollectedJobPostings,
)
from job_radar_phone.domain.application_text_template import (
    UnfillablePlaceholderError,
)
from job_radar_phone.domain.collected_job_posting import (
    AgentDecision,
    AlreadyAppliedError,
    ApplicationStatus,
    InvalidAgentDecisionError,
)
from job_radar_phone.infrastructure.agent_api_responses import (
    AgentBriefResponse,
    JobPostingDetailResponse,
    JobPostingSummaryResponse,
)

LOOPBACK_HOST = "127.0.0.1"
JOB_POSTINGS_PATH = "/job-postings"
DECISION_PATH_SUFFIX = "/decision"
AGENT_BRIEF_PATH_SUFFIX = "/agent-brief"
APPLICATION_BASE_TEXT_PATH = "/application-base-text"
EVERY_STATUS_FILTER = "all"
MAXIMUM_REQUEST_BODY_BYTES = 10_000


class AgentApiRequestError(Exception):
    def __init__(self, http_status: HTTPStatus, message: str) -> None:
        super().__init__(message)
        self.http_status = http_status


def _application_status_from_text(status_text: str) -> ApplicationStatus:
    try:
        return ApplicationStatus(status_text)
    except ValueError:
        allowed_statuses = ", ".join(status.value for status in ApplicationStatus)
        raise AgentApiRequestError(
            HTTPStatus.BAD_REQUEST, f"status must be one of: {allowed_statuses}"
        ) from None


def _moment_from_text(moment_text: str) -> datetime:
    try:
        return datetime.fromisoformat(moment_text)
    except ValueError:
        raise AgentApiRequestError(
            HTTPStatus.BAD_REQUEST, "collected_since must be an ISO 8601 date or date and time"
        ) from None


def _agent_decision_from_body(request_body: bytes) -> AgentDecision:
    try:
        decision_fields = json.loads(request_body)
    except ValueError:
        raise AgentApiRequestError(HTTPStatus.BAD_REQUEST, "the body must be JSON") from None
    if not isinstance(decision_fields, dict) or not isinstance(decision_fields.get("status"), str):
        raise AgentApiRequestError(HTTPStatus.BAD_REQUEST, 'the body needs a "status" text')
    note = decision_fields.get("note", "")
    if not isinstance(note, str):
        raise AgentApiRequestError(HTTPStatus.BAD_REQUEST, '"note" must be text')
    try:
        return AgentDecision(_application_status_from_text(decision_fields["status"]), note)
    except InvalidAgentDecisionError as invalid_decision:
        raise AgentApiRequestError(HTTPStatus.BAD_REQUEST, str(invalid_decision)) from None


class _AgentApiRequestHandler(BaseHTTPRequestHandler):
    review_collected_job_postings: ReviewCollectedJobPostings
    agent_api_key: str

    def do_GET(self) -> None:  # noqa: N802 - the name http.server calls
        self._answer(self._handle_get)

    def do_POST(self) -> None:  # noqa: N802 - the name http.server calls
        self._answer(self._handle_post)

    def _answer(self, handle_request: Callable[[SplitResult], tuple[HTTPStatus, Any]]) -> None:
        try:
            self._require_agent_api_key()
            http_status, response_fields = handle_request(urlsplit(self.path))
        except AgentApiRequestError as request_error:
            http_status, response_fields = request_error.http_status, {"error": str(request_error)}
        except CollectedJobPostingNotFoundError:
            http_status, response_fields = HTTPStatus.NOT_FOUND, {"error": "no such job posting"}
        except ApplicationBaseTextNotSetUpError:
            http_status, response_fields = (
                HTTPStatus.NOT_FOUND,
                {"error": "the owner has not written the base application text yet"},
            )
        except UnfillablePlaceholderError as unfillable_placeholder:
            http_status, response_fields = (
                HTTPStatus.UNPROCESSABLE_ENTITY,
                {"error": str(unfillable_placeholder)},
            )
        except AlreadyAppliedError:
            http_status, response_fields = (
                HTTPStatus.CONFLICT,
                {"error": "already applied to this posting: nothing was changed"},
            )
        response_body = json.dumps(response_fields, ensure_ascii=False).encode("utf-8")
        self.send_response(http_status)
        if http_status == HTTPStatus.UNAUTHORIZED:
            self.send_header("WWW-Authenticate", "Bearer")
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(response_body)))
        self.end_headers()
        self.wfile.write(response_body)

    def _require_agent_api_key(self) -> None:
        expected_header = f"Bearer {self.agent_api_key}".encode()
        received_header = self.headers.get("Authorization", "").encode()
        if not hmac.compare_digest(received_header, expected_header):
            raise AgentApiRequestError(HTTPStatus.UNAUTHORIZED, "missing or wrong API key")

    def _handle_get(self, request_url: SplitResult) -> tuple[HTTPStatus, Any]:
        if request_url.path == JOB_POSTINGS_PATH:
            return HTTPStatus.OK, self._list_job_postings(parse_qs(request_url.query))
        if request_url.path == APPLICATION_BASE_TEXT_PATH:
            return HTTPStatus.OK, {
                "application_base_text": (
                    self.review_collected_job_postings.get_application_base_text()
                )
            }
        if request_url.path.endswith(AGENT_BRIEF_PATH_SUFFIX):
            unique_key = self._unique_key_in(request_url.path, AGENT_BRIEF_PATH_SUFFIX)
            return HTTPStatus.OK, AgentBriefResponse.from_agent_brief(
                self.review_collected_job_postings.get_agent_brief(unique_key)
            ).as_json()
        unique_key = self._unique_key_in(request_url.path, path_suffix="")
        collected_job_posting = self.review_collected_job_postings.get_collected_job_posting(
            unique_key
        )
        return HTTPStatus.OK, JobPostingDetailResponse.from_collected_job_posting(
            collected_job_posting
        ).as_json()

    def _list_job_postings(self, query_parameters: dict[str, list[str]]) -> dict[str, Any]:
        """Pending postings by default; status=all lists every status."""
        status_text = query_parameters.get("status", [ApplicationStatus.PENDING])[0]
        collected_since_texts = query_parameters.get("collected_since")
        collected_job_postings = self.review_collected_job_postings.list_collected_job_postings(
            application_status=(
                None
                if status_text == EVERY_STATUS_FILTER
                else _application_status_from_text(status_text)
            ),
            collected_since=(
                _moment_from_text(collected_since_texts[0]) if collected_since_texts else None
            ),
        )
        return {
            "job_postings": [
                JobPostingSummaryResponse.from_collected_job_posting(posting).as_json()
                for posting in collected_job_postings
            ]
        }

    def _handle_post(self, request_url: SplitResult) -> tuple[HTTPStatus, Any]:
        unique_key = self._unique_key_in(request_url.path, path_suffix=DECISION_PATH_SUFFIX)
        agent_decision = _agent_decision_from_body(self._read_request_body())
        collected_job_posting = self.review_collected_job_postings.record_agent_decision(
            unique_key, agent_decision
        )
        return HTTPStatus.OK, JobPostingDetailResponse.from_collected_job_posting(
            collected_job_posting
        ).as_json()

    def _unique_key_in(self, request_path: str, path_suffix: str) -> str:
        """Reads "gupy:123" out of /job-postings/gupy:123{path_suffix}."""
        prefix = f"{JOB_POSTINGS_PATH}/"
        if not request_path.startswith(prefix) or not request_path.endswith(path_suffix):
            raise AgentApiRequestError(HTTPStatus.NOT_FOUND, "unknown path")
        encoded_unique_key = request_path[len(prefix) : len(request_path) - len(path_suffix)]
        if not encoded_unique_key or "/" in encoded_unique_key:
            raise AgentApiRequestError(HTTPStatus.NOT_FOUND, "unknown path")
        return unquote(encoded_unique_key)

    def _read_request_body(self) -> bytes:
        try:
            body_length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            raise AgentApiRequestError(HTTPStatus.BAD_REQUEST, "bad Content-Length") from None
        if not 0 <= body_length <= MAXIMUM_REQUEST_BODY_BYTES:
            raise AgentApiRequestError(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, "body too large")
        return self.rfile.read(body_length)


def build_agent_http_server(
    review_collected_job_postings: ReviewCollectedJobPostings,
    agent_api_key: str,
    port: int,
) -> HTTPServer:
    """Port 0 picks a free port (tests). One request at a time, which is what the single
    SQLite connection needs and plenty for one agent."""
    if not agent_api_key:
        raise ValueError("the agent API key is empty")
    request_handler_class = type(
        "AgentApiRequestHandler",
        (_AgentApiRequestHandler,),
        {
            "review_collected_job_postings": review_collected_job_postings,
            "agent_api_key": agent_api_key,
        },
    )
    return HTTPServer((LOOPBACK_HOST, port), request_handler_class)
