"""The agent's whole flow: the collector keeps postings in a real SQLite file, then an agent
lists them, reads a brief, applies and is stopped from applying twice, all over HTTP. Only
the job site, the chat and the base text file are fakes."""

from collections.abc import Iterator
from http import HTTPStatus
from pathlib import Path

import pytest

from job_radar_phone.application.collect_new_job_postings import CollectNewJobPostings
from job_radar_phone.application.review_collected_job_postings import ReviewCollectedJobPostings
from job_radar_phone.infrastructure.job_collection_settings_file import (
    read_job_collection_settings,
)
from job_radar_phone.infrastructure.sqlite_job_posting_repository import (
    SqliteJobPostingRepository,
)
from tests.agent_api_client import running_agent_api, send_request
from tests.conftest import CURRENT_TIME, JobPostingFactory
from tests.fakes import (
    FakeJobSiteCollector,
    FixedApplicationBaseTextSource,
    RecordingJobPostingNotifier,
)

APPLICATION_BASE_TEXT = "Olá, equipe da {company_name}! Tenho interesse na vaga {job_title}."


@pytest.fixture
def agent_api_address(tmp_path: Path, make_job_posting: JobPostingFactory) -> Iterator[str]:
    """Two postings collected with the real filter rules: gupy-like:1 at ACME, and the same
    job re-posted as gupy-like:2."""
    history_path = tmp_path / "seen_job_postings.sqlite3"
    collector_repository = SqliteJobPostingRepository(history_path)
    CollectNewJobPostings(
        job_site_collectors=[
            FakeJobSiteCollector(
                "gupy-like",
                [
                    make_job_posting(
                        source_site_name="gupy-like", id_on_source_site="1", company_name="ACME"
                    ),
                    make_job_posting(
                        source_site_name="gupy-like", id_on_source_site="2", company_name="ACME"
                    ),
                ],
            )
        ],
        job_filter_rules=read_job_collection_settings().job_filter_rules,
        seen_job_posting_repository=collector_repository,
        job_posting_notifier=RecordingJobPostingNotifier(),
        current_time_provider=lambda: CURRENT_TIME,
    ).run()
    collector_repository.close()

    api_repository = SqliteJobPostingRepository(history_path)
    review = ReviewCollectedJobPostings(
        api_repository, FixedApplicationBaseTextSource(APPLICATION_BASE_TEXT), lambda: CURRENT_TIME
    )
    with running_agent_api(review) as address:
        yield address
    api_repository.close()


def apply_to(agent_api_address: str, unique_key: str) -> int:
    http_status, _ = send_request(
        f"{agent_api_address}/job-postings/{unique_key}/decision",
        {"status": "applied", "note": "sent the resume"},
    )
    return http_status


def listed_keys(agent_api_address: str, status: str) -> list[str]:
    _, response_fields = send_request(f"{agent_api_address}/job-postings?status={status}")
    return [posting["unique_key"] for posting in response_fields["job_postings"]]


def test_collected_postings_wait_for_the_agent_as_pending(agent_api_address: str) -> None:
    assert listed_keys(agent_api_address, "pending") == ["gupy-like:1", "gupy-like:2"]


def test_brief_brings_the_text_filled_for_that_company(agent_api_address: str) -> None:
    _, brief = send_request(f"{agent_api_address}/job-postings/gupy-like:1/agent-brief")

    assert brief["application_text"] == (
        "Olá, equipe da ACME! Tenho interesse na vaga Desenvolvedor Back-end Pleno."
    )


def test_applied_posting_moves_from_pending_to_the_history(agent_api_address: str) -> None:
    apply_to(agent_api_address, "gupy-like:1")

    assert listed_keys(agent_api_address, "applied") == ["gupy-like:1"]
    assert listed_keys(agent_api_address, "pending") == ["gupy-like:2"]


def test_applying_twice_is_refused(agent_api_address: str) -> None:
    apply_to(agent_api_address, "gupy-like:1")

    assert apply_to(agent_api_address, "gupy-like:1") == HTTPStatus.CONFLICT


def test_re_posted_job_shows_it_was_already_applied_to(agent_api_address: str) -> None:
    apply_to(agent_api_address, "gupy-like:1")

    _, re_posted_job = send_request(f"{agent_api_address}/job-postings/gupy-like:2")

    assert re_posted_job["possible_duplicates"] == [
        {"unique_key": "gupy-like:1", "application_status": "applied"}
    ]
