"""An AI agent that reads the agent API and sends the day's applications. The owner picks
which agents to use; the bot itself never applies. Each agent is one adapter."""

from enum import StrEnum
from typing import Protocol


class AgentFailureReason(StrEnum):
    OUT_OF_TOKENS = "out_of_tokens"
    """Out of tokens, credits or quota for now."""
    RATE_LIMITED = "rate_limited"
    NOT_INSTALLED = "not_installed"
    TIMED_OUT = "timed_out"
    FAILED = "failed"
    """Any other error."""


class ApplicationSendingAgentFailedError(Exception):
    """The agent could not finish its round; the next agent in the order is tried."""

    def __init__(self, failure_reason: AgentFailureReason, detail: str) -> None:
        super().__init__(f"{failure_reason}: {detail}")
        self.failure_reason = failure_reason
        self.detail = detail


class ApplicationSendingAgent(Protocol):
    @property
    def agent_name(self) -> str: ...

    def run_application_round(self) -> None:
        """Works through the pending postings once. Raises ApplicationSendingAgentFailedError
        when it cannot finish."""
        ...
