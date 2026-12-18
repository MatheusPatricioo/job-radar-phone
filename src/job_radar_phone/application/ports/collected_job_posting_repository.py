"""Reads the collected job postings and stores the AI agent's decision about each one."""

from datetime import datetime
from typing import Protocol

from job_radar_phone.domain.collected_job_posting import (
    AgentDecision,
    ApplicationStatus,
    CollectedJobPosting,
)


class CollectedJobPostingRepository(Protocol):
    def list_collected_job_postings(
        self, application_status: ApplicationStatus | None, collected_since: datetime | None
    ) -> list[CollectedJobPosting]:
        """Oldest first; a None filter is not applied."""
        ...

    def find_collected_job_posting(self, unique_key: str) -> CollectedJobPosting | None: ...

    def record_agent_decision(
        self, unique_key: str, agent_decision: AgentDecision, decided_at: datetime
    ) -> bool:
        """False when no posting has that key, or it is already applied (never changed)."""
        ...
