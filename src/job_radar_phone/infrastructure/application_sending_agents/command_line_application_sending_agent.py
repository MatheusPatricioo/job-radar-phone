"""An agent run as a command-line program, like Claude Code (`claude -p`). The round's
instructions go in through stdin, so they never show up in the process list. Its output is
read only to tell why it failed, which picks the reason the next agent is tried."""

import re
import subprocess
from collections.abc import Callable
from dataclasses import dataclass

from job_radar_phone.application.ports.application_sending_agent import (
    AgentFailureReason,
    ApplicationSendingAgentFailedError,
)

OUT_OF_TOKENS_PATTERN = re.compile(
    r"usage limit|quota|credit balance|out of (tokens|credits)|insufficient[_ ]credit",
    re.IGNORECASE,
)
RATE_LIMITED_PATTERN = re.compile(r"rate[_ ]limit|too many requests|\b429\b", re.IGNORECASE)
MAXIMUM_DETAIL_LENGTH = 300


@dataclass(frozen=True)
class FinishedCommand:
    exit_code: int
    output: str
    """Standard output and error together."""


CommandRunner = Callable[[list[str], str, float], FinishedCommand]
"""Runs a command with this stdin and timeout in seconds. Raises FileNotFoundError when the
program is missing and subprocess.TimeoutExpired when it runs too long."""


def run_command_with_subprocess(
    command: list[str], standard_input: str, timeout_seconds: float
) -> FinishedCommand:
    finished_process = subprocess.run(  # noqa: S603 - the command comes from the owner's config
        command,
        input=standard_input,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout_seconds,
        check=False,
    )
    return FinishedCommand(
        finished_process.returncode, finished_process.stdout + finished_process.stderr
    )


def failure_reason_for(output: str) -> AgentFailureReason:
    """Out of tokens is checked first: quota messages often mention rate limits too."""
    if OUT_OF_TOKENS_PATTERN.search(output):
        return AgentFailureReason.OUT_OF_TOKENS
    if RATE_LIMITED_PATTERN.search(output):
        return AgentFailureReason.RATE_LIMITED
    return AgentFailureReason.FAILED


class CommandLineApplicationSendingAgent:
    def __init__(
        self,
        agent_name: str,
        command: list[str],
        round_instructions: str,
        timeout_seconds: float,
        run_command: CommandRunner = run_command_with_subprocess,
    ) -> None:
        self._agent_name = agent_name
        self._command = command
        self._round_instructions = round_instructions
        self._timeout_seconds = timeout_seconds
        self._run_command = run_command

    @property
    def agent_name(self) -> str:
        return self._agent_name

    def run_application_round(self) -> None:
        try:
            finished_command = self._run_command(
                self._command, self._round_instructions, self._timeout_seconds
            )
        except FileNotFoundError:
            raise ApplicationSendingAgentFailedError(
                AgentFailureReason.NOT_INSTALLED, f"{self._command[0]} not found"
            ) from None
        except subprocess.TimeoutExpired:
            raise ApplicationSendingAgentFailedError(
                AgentFailureReason.TIMED_OUT, f"no answer in {self._timeout_seconds:.0f} s"
            ) from None
        if finished_command.exit_code != 0:
            raise ApplicationSendingAgentFailedError(
                failure_reason_for(finished_command.output),
                f"exit code {finished_command.exit_code}: "
                f"{finished_command.output.strip()[-MAXIMUM_DETAIL_LENGTH:]}",
            )
