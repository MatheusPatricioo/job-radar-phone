import pytest

from job_radar_phone.domain.collected_job_posting import (
    MAXIMUM_AGENT_NOTE_LENGTH,
    AgentDecision,
    ApplicationStatus,
    InvalidAgentDecisionError,
    same_job_key,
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
