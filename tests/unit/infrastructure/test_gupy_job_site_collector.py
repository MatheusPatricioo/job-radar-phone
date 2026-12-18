import json
from datetime import datetime
from pathlib import Path
from typing import Any

import pytest

from job_radar_phone.application.ports.job_site_collector import JobSiteUnavailableError
from job_radar_phone.domain.job_posting import JobPosting
from job_radar_phone.infrastructure.job_site_collectors.gupy_job_site_collector import (
    GupyJobSiteCollector,
    fetch_json_over_https,
)

SAMPLE_RESPONSE_PATH = Path(__file__).parent / "sample_responses" / "gupy_job_search_php.json"


@pytest.fixture
def sample_gupy_answer() -> dict[str, Any]:
    """A real answer to a "php" search, trimmed to one hybrid and one remote posting."""
    sample_answer: dict[str, Any] = json.loads(SAMPLE_RESPONSE_PATH.read_text(encoding="utf-8"))
    return sample_answer


@pytest.fixture
def collected_job_postings(sample_gupy_answer: dict[str, Any]) -> list[JobPosting]:
    collector = GupyJobSiteCollector("php", fetch_json=lambda url: sample_gupy_answer)
    return collector.collect_job_postings()


def test_every_posting_in_the_answer_is_collected(
    collected_job_postings: list[JobPosting],
) -> None:
    assert len(collected_job_postings) == 2


def test_posting_is_identified_by_its_gupy_id(
    collected_job_postings: list[JobPosting], sample_gupy_answer: dict[str, Any]
) -> None:
    first_gupy_id = str(sample_gupy_answer["data"][0]["id"])

    assert collected_job_postings[0].unique_key == f"gupy:{first_gupy_id}"


def test_posting_keeps_the_gupy_link_to_apply_by_hand(
    collected_job_postings: list[JobPosting], sample_gupy_answer: dict[str, Any]
) -> None:
    assert collected_job_postings[0].url == sample_gupy_answer["data"][0]["jobUrl"]


def test_hybrid_posting_is_not_remote(collected_job_postings: list[JobPosting]) -> None:
    assert not collected_job_postings[0].is_remote


def test_remote_posting_is_remote(collected_job_postings: list[JobPosting]) -> None:
    assert collected_job_postings[1].is_remote


def test_search_term_is_sent_in_the_request() -> None:
    requested_urls: list[str] = []

    def record_request(url: str) -> dict[str, Any]:
        requested_urls.append(url)
        return {"data": [], "pagination": {"total": 0}}

    GupyJobSiteCollector("python django", fetch_json=record_request).collect_job_postings()

    assert "jobName=python+django" in requested_urls[0]


def test_network_failure_is_reported_as_unavailable_site() -> None:
    def fail_like_a_dropped_connection(url: str) -> Any:
        raise OSError("connection reset")

    collector = GupyJobSiteCollector("php", fetch_json=fail_like_a_dropped_connection)

    with pytest.raises(JobSiteUnavailableError):
        collector.collect_job_postings()


def test_answer_in_an_unknown_shape_is_reported_as_unavailable_site() -> None:
    collector = GupyJobSiteCollector("php", fetch_json=lambda url: {"jobs": []})

    with pytest.raises(JobSiteUnavailableError):
        collector.collect_job_postings()


def test_publication_date_is_read_with_its_time_zone(
    collected_job_postings: list[JobPosting], sample_gupy_answer: dict[str, Any]
) -> None:
    expected_published_at = datetime.fromisoformat(sample_gupy_answer["data"][0]["publishedDate"])

    assert collected_job_postings[0].published_at == expected_published_at


def test_city_is_kept_for_the_location_filter(
    collected_job_postings: list[JobPosting], sample_gupy_answer: dict[str, Any]
) -> None:
    assert collected_job_postings[0].city == sample_gupy_answer["data"][0]["city"]


def test_fetching_a_url_that_is_not_https_is_refused() -> None:
    with pytest.raises(ValueError, match="https"):
        fetch_json_over_https("file:///etc/passwd")


def test_next_page_is_fetched_while_the_site_has_more_postings(
    sample_gupy_answer: dict[str, Any],
) -> None:
    first_job, second_job = sample_gupy_answer["data"]
    pages = iter(
        [
            {"data": [first_job], "pagination": {"total": 2}},
            {"data": [second_job], "pagination": {"total": 2}},
        ]
    )
    collector = GupyJobSiteCollector("php", fetch_json=lambda url: next(pages))

    assert len(collector.collect_job_postings()) == 2
