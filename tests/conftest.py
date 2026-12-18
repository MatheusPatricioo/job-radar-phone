from collections.abc import Callable
from typing import Any

import pytest

from job_radar_phone.domain.job_posting import JobPosting

JobPostingFactory = Callable[..., JobPosting]


@pytest.fixture
def make_job_posting() -> JobPostingFactory:
    """A remote Python backend posting; each test overrides only the fields it is about."""

    def build_job_posting(**overridden_fields: Any) -> JobPosting:
        fields: dict[str, Any] = {
            "source_site_name": "example-jobs",
            "id_on_source_site": "1001",
            "title": "Python Backend Developer",
            "company_name": "Example Company",
            "location": "Remote, Brazil",
            "url": "https://jobs.example.com/1001",
            "description": "Build APIs with Python and SQL.",
            "is_remote": True,
        }
        fields.update(overridden_fields)
        return JobPosting(**fields)

    return build_job_posting
