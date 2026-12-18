"""What the owner's AI agent can do with the collected postings: list them, read one and
record what it decided. Any agent can be plugged in through the HTTP API on top of this."""

from collections.abc import Callable
from datetime import UTC, datetime

from job_radar_phone.application.ports.collected_job_posting_repository import (
    CollectedJobPostingRepository,
)
from job_radar_phone.domain.collected_job_posting import (
    AgentDecision,
    ApplicationStatus,
    CollectedJobPosting,
)


class CollectedJobPostingNotFoundError(LookupError):
    pass


class ReviewCollectedJobPostings:
    def __init__(
        self,
        collected_job_posting_repository: CollectedJobPostingRepository,
        current_time_provider: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._collected_job_posting_repository = collected_job_posting_repository
        self._current_time_provider = current_time_provider

    def list_collected_job_postings(
        self,
        application_status: ApplicationStatus | None = None,
        collected_since: datetime | None = None,
    ) -> list[CollectedJobPosting]:
        return self._collected_job_posting_repository.list_collected_job_postings(
            application_status, collected_since
        )

    def get_collected_job_posting(self, unique_key: str) -> CollectedJobPosting:
        collected_job_posting = self._collected_job_posting_repository.find_collected_job_posting(
            unique_key
        )
        if collected_job_posting is None:
            raise CollectedJobPostingNotFoundError(unique_key)
        return collected_job_posting

    def record_agent_decision(
        self, unique_key: str, agent_decision: AgentDecision
    ) -> CollectedJobPosting:
        was_recorded = self._collected_job_posting_repository.record_agent_decision(
            unique_key, agent_decision, self._current_time_provider()
        )
        if not was_recorded:
            raise CollectedJobPostingNotFoundError(unique_key)
        return self.get_collected_job_posting(unique_key)
