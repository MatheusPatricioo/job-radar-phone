import logging

import pytest

from job_radar_phone.application.ports.application_sending_agent import AgentFailureReason
from job_radar_phone.application.run_application_round_with_fallback import (
    AgentAttempt,
    RunApplicationRoundWithFallback,
)
from tests.fakes import (
    CrashingApplicationSendingAgent,
    FailingApplicationSendingAgent,
    FinishingApplicationSendingAgent,
)


@pytest.fixture
def backup_agent() -> FinishingApplicationSendingAgent:
    return FinishingApplicationSendingAgent("backup-agent")


def test_first_agent_that_finishes_ends_the_round(
    backup_agent: FinishingApplicationSendingAgent,
) -> None:
    first_agent = FinishingApplicationSendingAgent("first-agent")

    report = RunApplicationRoundWithFallback([first_agent, backup_agent]).run()

    assert report.agent_that_finished == "first-agent"
    assert backup_agent.rounds_run == 0


@pytest.mark.parametrize("failure_reason", list(AgentFailureReason))
def test_next_agent_is_called_when_one_fails(
    failure_reason: AgentFailureReason, backup_agent: FinishingApplicationSendingAgent
) -> None:
    failing_agent = FailingApplicationSendingAgent("failing-agent", failure_reason)

    report = RunApplicationRoundWithFallback([failing_agent, backup_agent]).run()

    assert report.agent_that_finished == "backup-agent"
    assert report.attempts[0] == AgentAttempt("failing-agent", failure_reason, "fake failure")


def test_next_agent_is_called_when_an_adapter_crashes(
    backup_agent: FinishingApplicationSendingAgent,
) -> None:
    report = RunApplicationRoundWithFallback(
        [CrashingApplicationSendingAgent(), backup_agent]
    ).run()

    assert report.attempts[0].failure_reason == AgentFailureReason.FAILED
    assert report.agent_that_finished == "backup-agent"


def test_round_where_every_agent_fails_has_no_agent_that_finished() -> None:
    report = RunApplicationRoundWithFallback(
        [
            FailingApplicationSendingAgent("first-agent", AgentFailureReason.OUT_OF_TOKENS),
            FailingApplicationSendingAgent("second-agent", AgentFailureReason.NOT_INSTALLED),
        ]
    ).run()

    assert report.agent_that_finished is None
    assert [attempt.agent_name for attempt in report.attempts] == ["first-agent", "second-agent"]


def test_each_fall_through_is_logged_with_its_reason(
    backup_agent: FinishingApplicationSendingAgent, caplog: pytest.LogCaptureFixture
) -> None:
    failing_agent = FailingApplicationSendingAgent("failing-agent", AgentFailureReason.RATE_LIMITED)

    with caplog.at_level(logging.INFO):
        RunApplicationRoundWithFallback([failing_agent, backup_agent]).run()

    assert "failing-agent fell through (rate_limited)" in caplog.text
    assert "backup-agent finished" in caplog.text


def test_chain_without_agents_is_refused() -> None:
    with pytest.raises(ValueError):
        RunApplicationRoundWithFallback([])
