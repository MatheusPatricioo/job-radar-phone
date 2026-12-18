"""The command runner is faked: no agent program is ever started here."""

import subprocess

import pytest

from job_radar_phone.application.ports.application_sending_agent import (
    AgentFailureReason,
    ApplicationSendingAgentFailedError,
)
from job_radar_phone.infrastructure.application_sending_agents.command_line_application_sending_agent import (  # noqa: E501
    CommandLineApplicationSendingAgent,
    CommandRunner,
    FinishedCommand,
)

ROUND_INSTRUCTIONS = "Apply to the pending postings through the agent API."


def agent_whose_command(run_command: CommandRunner) -> CommandLineApplicationSendingAgent:
    return CommandLineApplicationSendingAgent(
        agent_name="example-agent",
        command=["example-agent", "--print"],
        round_instructions=ROUND_INSTRUCTIONS,
        timeout_seconds=60,
        run_command=run_command,
    )


def agent_whose_command_ends_with(
    exit_code: int, output: str
) -> CommandLineApplicationSendingAgent:
    return agent_whose_command(lambda command, stdin, timeout: FinishedCommand(exit_code, output))


def failure_reason_of(agent: CommandLineApplicationSendingAgent) -> AgentFailureReason:
    with pytest.raises(ApplicationSendingAgentFailedError) as agent_failure:
        agent.run_application_round()
    return agent_failure.value.failure_reason


def test_instructions_go_to_the_command_through_stdin() -> None:
    received_standard_inputs: list[str] = []

    def recording_runner(command: list[str], stdin: str, timeout: float) -> FinishedCommand:
        received_standard_inputs.append(stdin)
        return FinishedCommand(0, "done")

    agent_whose_command(recording_runner).run_application_round()

    assert received_standard_inputs == [ROUND_INSTRUCTIONS]


def test_missing_program_is_not_installed() -> None:
    def missing_program(command: list[str], stdin: str, timeout: float) -> FinishedCommand:
        raise FileNotFoundError(command[0])

    assert failure_reason_of(agent_whose_command(missing_program)) == (
        AgentFailureReason.NOT_INSTALLED
    )


def test_program_that_runs_too_long_timed_out() -> None:
    def slow_program(command: list[str], stdin: str, timeout: float) -> FinishedCommand:
        raise subprocess.TimeoutExpired(command, timeout)

    assert failure_reason_of(agent_whose_command(slow_program)) == AgentFailureReason.TIMED_OUT


def test_usage_limit_message_means_out_of_tokens() -> None:
    agent = agent_whose_command_ends_with(1, "Claude usage limit reached. Resets at 6pm.")

    assert failure_reason_of(agent) == AgentFailureReason.OUT_OF_TOKENS


def test_too_many_requests_message_means_rate_limited() -> None:
    agent = agent_whose_command_ends_with(1, "HTTP 429 Too Many Requests")

    assert failure_reason_of(agent) == AgentFailureReason.RATE_LIMITED


def test_other_error_exit_means_failed() -> None:
    agent = agent_whose_command_ends_with(2, "unexpected error")

    assert failure_reason_of(agent) == AgentFailureReason.FAILED
