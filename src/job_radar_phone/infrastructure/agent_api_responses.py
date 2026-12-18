"""The JSON bodies the agent API answers with. They are the contract with the owner's agent,
kept apart from the domain: renaming a domain field cannot silently change what the agent
reads. Dates are ISO 8601 text."""

from dataclasses import asdict, dataclass
from datetime import datetime
from typing import Any

from job_radar_phone.application.review_collected_job_postings import AgentBrief
from job_radar_phone.domain.collected_job_posting import CollectedJobPosting


def _iso_text_or_none(moment: datetime | None) -> str | None:
    return moment.isoformat() if moment else None


@dataclass(frozen=True)
class PossibleDuplicateResponse:
    unique_key: str
    application_status: str


@dataclass(frozen=True)
class JobPostingSummaryResponse:
    """One posting in a list: no description, to keep lists small."""

    unique_key: str
    source_site_name: str
    title: str
    company_name: str
    location: str
    url: str
    published_at: str | None
    first_seen_at: str
    application_status: str
    agent_note: str
    status_updated_at: str | None
    possible_duplicates: list[PossibleDuplicateResponse]

    @classmethod
    def from_collected_job_posting(
        cls, collected_job_posting: CollectedJobPosting
    ) -> "JobPostingSummaryResponse":
        return cls(**_summary_fields(collected_job_posting))

    def as_json(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class JobPostingDetailResponse(JobPostingSummaryResponse):
    description: str

    @classmethod
    def from_collected_job_posting(
        cls, collected_job_posting: CollectedJobPosting
    ) -> "JobPostingDetailResponse":
        return cls(
            **_summary_fields(collected_job_posting),
            description=collected_job_posting.description,
        )


@dataclass(frozen=True)
class AgentBriefResponse:
    """Only what applying needs, so the agent spends fewer tokens."""

    unique_key: str
    title: str
    company_name: str
    location: str
    url: str
    description: str
    published_at: str | None
    application_status: str
    possible_duplicates: list[PossibleDuplicateResponse]
    application_text: str
    """The base text filled for this posting."""

    @classmethod
    def from_agent_brief(cls, agent_brief: AgentBrief) -> "AgentBriefResponse":
        collected_job_posting = agent_brief.collected_job_posting
        return cls(
            unique_key=collected_job_posting.unique_key,
            title=collected_job_posting.title,
            company_name=collected_job_posting.company_name,
            location=collected_job_posting.location,
            url=collected_job_posting.url,
            description=collected_job_posting.description,
            published_at=_iso_text_or_none(collected_job_posting.published_at),
            application_status=collected_job_posting.application_status.value,
            possible_duplicates=_possible_duplicate_responses(collected_job_posting),
            application_text=agent_brief.application_text,
        )

    def as_json(self) -> dict[str, Any]:
        return asdict(self)


def _possible_duplicate_responses(
    collected_job_posting: CollectedJobPosting,
) -> list[PossibleDuplicateResponse]:
    return [
        PossibleDuplicateResponse(duplicate.unique_key, duplicate.application_status.value)
        for duplicate in collected_job_posting.possible_duplicates
    ]


def _summary_fields(collected_job_posting: CollectedJobPosting) -> dict[str, Any]:
    return {
        "unique_key": collected_job_posting.unique_key,
        "source_site_name": collected_job_posting.source_site_name,
        "title": collected_job_posting.title,
        "company_name": collected_job_posting.company_name,
        "location": collected_job_posting.location,
        "url": collected_job_posting.url,
        "published_at": _iso_text_or_none(collected_job_posting.published_at),
        "first_seen_at": collected_job_posting.first_seen_at.isoformat(),
        "application_status": collected_job_posting.application_status.value,
        "agent_note": collected_job_posting.agent_note,
        "status_updated_at": _iso_text_or_none(collected_job_posting.status_updated_at),
        "possible_duplicates": _possible_duplicate_responses(collected_job_posting),
    }
