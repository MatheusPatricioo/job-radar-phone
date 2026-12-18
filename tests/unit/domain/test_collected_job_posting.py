from dataclasses import replace

import pytest

from job_radar_phone.domain.collected_job_posting import (
    MAXIMUM_AGENT_NOTE_LENGTH,
    AgentDecision,
    ApplicationStatus,
    CollectedJobPosting,
    InvalidAgentDecisionError,
    UnfillablePlaceholderError,
    application_text_for,
    same_job_key,
)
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


def test_decision_accepts_a_note_at_the_maximum_length() -> None:
    longest_note = "x" * MAXIMUM_AGENT_NOTE_LENGTH

    assert AgentDecision(ApplicationStatus.APPLIED, longest_note).note == longest_note


def test_decision_rejects_a_note_past_the_maximum_length() -> None:
    with pytest.raises(InvalidAgentDecisionError):
        AgentDecision(ApplicationStatus.APPLIED, "x" * (MAXIMUM_AGENT_NOTE_LENGTH + 1))


def test_same_job_key_ignores_case_accents_and_punctuation() -> None:
    assert same_job_key("ACME", "Desenvolvedor Back-end Júnior") == same_job_key(
        "acme", "desenvolvedor back end  junior"
    )


def test_same_job_key_differs_for_another_company() -> None:
    assert same_job_key("ACME", "Desenvolvedor Back-end") != same_job_key(
        "Other Company", "Desenvolvedor Back-end"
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
