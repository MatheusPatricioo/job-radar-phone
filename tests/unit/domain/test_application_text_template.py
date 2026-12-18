from dataclasses import replace

import pytest

from job_radar_phone.domain.application_text_template import (
    UnfillablePlaceholderError,
    application_text_for,
)
from job_radar_phone.domain.collected_job_posting import CollectedJobPosting
from tests.conftest import CURRENT_TIME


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
        first_seen_at=CURRENT_TIME,
    )


def test_application_text_fills_the_company_name(
    collected_job_posting: CollectedJobPosting,
) -> None:
    filled_text = application_text_for("Olá, {company_name}!", collected_job_posting)

    assert filled_text == "Olá, Example Company!"


def test_application_text_fills_the_job_title(collected_job_posting: CollectedJobPosting) -> None:
    filled_text = application_text_for("Vaga: {job_title}", collected_job_posting)

    assert filled_text == "Vaga: Desenvolvedor Back-end Pleno"


def test_application_text_fills_the_job_link(collected_job_posting: CollectedJobPosting) -> None:
    filled_text = application_text_for("Link: {job_link}", collected_job_posting)

    assert filled_text == "Link: https://jobs.example.com/1001"


def test_application_text_fills_the_location(collected_job_posting: CollectedJobPosting) -> None:
    filled_text = application_text_for("Em {location}", collected_job_posting)

    assert filled_text == "Em Belo Horizonte, Minas Gerais"


def test_application_text_fails_when_the_posting_has_no_value(
    collected_job_posting: CollectedJobPosting,
) -> None:
    posting_without_location = replace(collected_job_posting, location="")

    with pytest.raises(UnfillablePlaceholderError):
        application_text_for("Em {location}", posting_without_location)


def test_application_text_fails_on_an_unknown_placeholder(
    collected_job_posting: CollectedJobPosting,
) -> None:
    with pytest.raises(UnfillablePlaceholderError):
        application_text_for("Olá, {recruiter_name}", collected_job_posting)
