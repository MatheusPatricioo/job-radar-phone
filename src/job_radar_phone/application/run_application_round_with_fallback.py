"""Runs the application round with the first agent that works, in the owner's order: when
one is out of tokens, rate limited, missing, too slow or fails, the next one is called.

Never applying twice does not depend on this class: every agent records its decisions in the
agent API, which refuses a second "applied" (409). A later agent only sees what is still
pending, so the postings an earlier agent applied to before failing are not sent again."""

import logging
from dataclasses import dataclass, field

from job_radar_phone.application.ports.application_sending_agent import (
    AgentFailureReason,
    ApplicationSendingAgent,
    ApplicationSendingAgentFailedError,
)

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class AgentAttempt:
    agent_name: str
    failure_reason: AgentFailureReason | None
    """None when the agent finished its round."""
    detail: str = ""


@dataclass(frozen=True)
class ApplicationRoundReport:
    attempts: list[AgentAttempt] = field(default_factory=list)

    @property
    def agent_that_finished(self) -> str | None:
        last_attempt = self.attempts[-1] if self.attempts else None
        if last_attempt is None or last_attempt.failure_reason is not None:
            return None
        return last_attempt.agent_name


class RunApplicationRoundWithFallback:
    def __init__(self, agents_in_order_of_preference: list[ApplicationSendingAgent]) -> None:
        if not agents_in_order_of_preference:
            raise ValueError("at least one application sending agent is needed")
        self._agents_in_order_of_preference = agents_in_order_of_preference

    def run(self) -> ApplicationRoundReport:
        report = ApplicationRoundReport()
        for agent in self._agents_in_order_of_preference:
            attempt = self._attempt(agent)
            report.attempts.append(attempt)
            if attempt.failure_reason is None:
                break
        return report

    def _attempt(self, agent: ApplicationSendingAgent) -> AgentAttempt:
        logger.info("Application round: trying %s", agent.agent_name)
        try:
            agent.run_application_round()
        except ApplicationSendingAgentFailedError as agent_failure:
            logger.warning(
                "Application round: %s fell through (%s): %s",
                agent.agent_name,
                agent_failure.failure_reason,
                agent_failure.detail,
            )
            return AgentAttempt(
                agent.agent_name, agent_failure.failure_reason, agent_failure.detail
            )
        except Exception as unexpected_error:  # noqa: BLE001 - one broken adapter must not stop the chain
            logger.exception("Application round: %s crashed", agent.agent_name)
            return AgentAttempt(agent.agent_name, AgentFailureReason.FAILED, repr(unexpected_error))
        logger.info("Application round: %s finished", agent.agent_name)
        return AgentAttempt(agent.agent_name, failure_reason=None)
