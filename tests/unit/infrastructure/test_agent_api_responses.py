from datetime import UTC, datetime

import pytest

from job_radar_phone.application.review_collected_job_postings import AgentBrief
from job_radar_phone.domain.collected_job_posting import CollectedJobPosting
from job_radar_phone.infrastructure.agent_api_responses import (
    AgentBriefResponse,
    JobPostingSummaryResponse,
)


@pytest.fixture
def collected_job_posting() -> CollectedJobPosting:
    return CollectedJobPosting(
        unique_key="example-jobs:1001",
        source_site_name="example-jobs",
        title="Desenvolvedor Back-end Pleno",
        company_name="Example Company",
        location="Belo Horizonte, Minas Gerais",
        url="https://jobs.example.com/1001",
        description="Build APIs with Python and SQL.",
        published_at=None,
        first_seen_at=datetime(2026, 12, 18, 11, 0, tzinfo=UTC),
    )


def test_brief_answers_only_what_applying_needs(
    collected_job_posting: CollectedJobPosting,
) -> None:
    brief_json = AgentBriefResponse.from_agent_brief(
        AgentBrief(collected_job_posting, "Olá, Example Company!")
    ).as_json()

    assert set(brief_json) == {
        "unique_key",
        "title",
        "company_name",
        "location",
        "url",
        "description",
        "published_at",
        "application_status",
        "possible_duplicates",
        "application_text",
    }


def test_summary_writes_dates_as_iso_text(collected_job_posting: CollectedJobPosting) -> None:
    summary_json = JobPostingSummaryResponse.from_collected_job_posting(
        collected_job_posting
    ).as_json()

    assert summary_json["first_seen_at"] == "2026-12-18T11:00:00+00:00"
