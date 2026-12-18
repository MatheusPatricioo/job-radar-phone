"""A job posting the collector kept, and what the owner's AI agent decided to do with it.
The bot only collects; applying is the agent's job, and it records each decision here."""

import re
from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum

from job_radar_phone.domain.job_filter_rules import text_without_accents_in_lower_case

MAXIMUM_AGENT_NOTE_LENGTH = 500


class ApplicationStatus(StrEnum):
    PENDING = "pending"
    """Collected, no decision yet: every posting starts here."""
    APPLIED = "applied"
    """Final: an application cannot be taken back, so it never changes again."""
    SKIPPED = "skipped"


class InvalidAgentDecisionError(ValueError):
    pass


class AlreadyAppliedError(Exception):
    """The agent already applied to this posting: nothing is changed, nothing sent twice."""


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
class PossibleDuplicate:
    """Another collected posting with the same company and title, like a re-post or the
    same job on another site. Shown to the agent, never merged silently."""

    unique_key: str
    application_status: ApplicationStatus


def same_job_key(company_name: str, title: str) -> str:
    """Equal for "Dev Back-end Pleno" at "ACME" and "dev back end  pleno" at "Acme"."""
    return " | ".join(
        " ".join(re.findall(r"\w+", text_without_accents_in_lower_case(name)))
        for name in (company_name, title)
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
    possible_duplicates: list[PossibleDuplicate] = field(default_factory=list)

    @property
    def same_job_key(self) -> str:
        return same_job_key(self.company_name, self.title)


class UnfillablePlaceholderError(ValueError):
    """The base text has a placeholder this posting cannot fill: nothing is sent with a gap
    or with another company's details."""


_PLACEHOLDER_PATTERN = re.compile(r"\{(\w+)\}")


def application_text_for(
    application_base_text: str, collected_job_posting: CollectedJobPosting
) -> str:
    """Fills {company_name}, {job_title}, {job_link} and {location} with this posting's
    details. Any other single word in braces is an error; other braces stay as written."""
    placeholder_values = {
        "company_name": collected_job_posting.company_name,
        "job_title": collected_job_posting.title,
        "job_link": collected_job_posting.url,
        "location": collected_job_posting.location,
    }

    def filled_placeholder(placeholder_match: re.Match[str]) -> str:
        placeholder_name = placeholder_match.group(1)
        if placeholder_name not in placeholder_values:
            raise UnfillablePlaceholderError(f"unknown placeholder {{{placeholder_name}}}")
        placeholder_value = placeholder_values[placeholder_name].strip()
        if not placeholder_value:
            raise UnfillablePlaceholderError(
                f"this posting has no value for {{{placeholder_name}}}"
            )
        return placeholder_value

    return _PLACEHOLDER_PATTERN.sub(filled_placeholder, application_base_text)
