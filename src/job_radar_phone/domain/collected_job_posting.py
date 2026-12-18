"""A job posting the collector kept, and what the owner's AI agent decided to do with it.
The bot only collects; applying is the agent's job, and it records each decision here."""

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum

MAXIMUM_AGENT_NOTE_LENGTH = 500


class ApplicationStatus(StrEnum):
    PENDING = "pending"
    """Collected, no decision yet: every posting starts here."""
    APPLIED = "applied"
    SKIPPED = "skipped"


class InvalidAgentDecisionError(ValueError):
    pass


@dataclass(frozen=True)
class AgentDecision:
    application_status: ApplicationStatus
    note: str = ""
    """Short and for people to read, like "applied with the back-end resume"."""

    def __post_init__(self) -> None:
        if len(self.note) > MAXIMUM_AGENT_NOTE_LENGTH:
            raise InvalidAgentDecisionError(
                f"note longer than {MAXIMUM_AGENT_NOTE_LENGTH} characters"
            )


@dataclass(frozen=True)
class CollectedJobPosting:
    unique_key: str
    source_site_name: str
    title: str
    company_name: str
    location: str
    url: str
    description: str
    published_at: datetime | None
    first_seen_at: datetime
    """In UTC: when the collector kept it."""
    application_status: ApplicationStatus = ApplicationStatus.PENDING
    agent_note: str = ""
    status_updated_at: datetime | None = None
    """In UTC; None while the posting is still pending."""
