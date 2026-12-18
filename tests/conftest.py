from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest

from job_radar_phone.domain.job_posting import JobPosting

JobPostingFactory = Callable[..., JobPosting]

CURRENT_TIME = datetime(2026, 12, 18, 12, 0, tzinfo=UTC)
"""The clock every test runs at, so recency never depends on the real date."""


@pytest.fixture
def make_job_posting() -> JobPostingFactory:
    """A hybrid back-end posting in Belo Horizonte, published an hour before CURRENT_TIME;
    each test overrides only the fields it is about."""

    def build_job_posting(**overridden_fields: Any) -> JobPosting:
        fields: dict[str, Any] = {
            "source_site_name": "example-jobs",
            "id_on_source_site": "1001",
            "title": "Desenvolvedor Back-end Pleno",
            "company_name": "Example Company",
            "location": "Belo Horizonte, Minas Gerais",
            "url": "https://jobs.example.com/1001",
            "description": "Build APIs with Python and SQL.",
            "is_remote": False,
            "city": "Belo Horizonte",
            "published_at": CURRENT_TIME - timedelta(hours=1),
        }
        fields.update(overridden_fields)
        return JobPosting(**fields)

    return build_job_posting
