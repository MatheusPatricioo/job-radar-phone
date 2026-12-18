"""What the owner's AI agent can do with the collected postings: list them, read one, read
the base application text and record what it decided. Any agent can be plugged in through
the HTTP API on top of this."""

from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import UTC, datetime

from job_radar_phone.application.ports.application_base_text_source import (
    ApplicationBaseTextSource,
)
from job_radar_phone.application.ports.collected_job_posting_repository import (
    CollectedJobPostingRepository,
)
from job_radar_phone.domain.application_text_template import (
    application_text_for,
)
from job_radar_phone.domain.collected_job_posting import (
    AgentDecision,
    AlreadyAppliedError,
    ApplicationStatus,
    CollectedJobPosting,
    PossibleDuplicate,
)


class CollectedJobPostingNotFoundError(LookupError):
    pass


class ApplicationBaseTextNotSetUpError(LookupError):
    pass


@dataclass(frozen=True)
class AgentBrief:
    """Everything the agent needs to apply to one posting, in one answer."""

    collected_job_posting: CollectedJobPosting
    application_text: str
    """The base text with this posting's placeholders filled; the agent may still adjust it."""


class ReviewCollectedJobPostings:
    def __init__(
        self,
        collected_job_posting_repository: CollectedJobPostingRepository,
        application_base_text_source: ApplicationBaseTextSource,
        current_time_provider: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._collected_job_posting_repository = collected_job_posting_repository
        self._application_base_text_source = application_base_text_source
        self._current_time_provider = current_time_provider

    def list_collected_job_postings(
        self,
        application_status: ApplicationStatus | None = ApplicationStatus.PENDING,
        collected_since: datetime | None = None,
    ) -> list[CollectedJobPosting]:
        """Pending by default: the agent's work to do. None lists every status."""
        listed_job_postings = self._collected_job_posting_repository.list_collected_job_postings(
            application_status, collected_since
        )
        return self._with_possible_duplicates(listed_job_postings)

    def get_collected_job_posting(self, unique_key: str) -> CollectedJobPosting:
        collected_job_posting = self._collected_job_posting_repository.find_collected_job_posting(
            unique_key
        )
        if collected_job_posting is None:
            raise CollectedJobPostingNotFoundError(unique_key)
        return self._with_possible_duplicates([collected_job_posting])[0]

    def get_application_base_text(self) -> str:
        application_base_text = self._application_base_text_source.read_application_base_text()
        if application_base_text is None:
            raise ApplicationBaseTextNotSetUpError()
        return application_base_text

    def get_agent_brief(self, unique_key: str) -> AgentBrief:
        """Raises UnfillablePlaceholderError when the base text cannot fit this posting."""
        collected_job_posting = self.get_collected_job_posting(unique_key)
        return AgentBrief(
            collected_job_posting,
            application_text_for(self.get_application_base_text(), collected_job_posting),
        )

    def record_agent_decision(
        self, unique_key: str, agent_decision: AgentDecision
    ) -> CollectedJobPosting:
        """Raises AlreadyAppliedError, changing nothing, for a posting already applied to."""
        if self.get_collected_job_posting(unique_key).application_status == (
            ApplicationStatus.APPLIED
        ):
            raise AlreadyAppliedError(unique_key)
        was_recorded = self._collected_job_posting_repository.record_agent_decision(
            unique_key, agent_decision, self._current_time_provider()
        )
        if not was_recorded:
            raise AlreadyAppliedError(unique_key)
        return self.get_collected_job_posting(unique_key)

    def _with_possible_duplicates(
        self, job_postings: list[CollectedJobPosting]
    ) -> list[CollectedJobPosting]:
        # shortcut: reads the whole history per request; fine for thousands of rows on the
        # phone, store same_job_key in an indexed column past that.
        every_job_posting = self._collected_job_posting_repository.list_collected_job_postings(
            None, None
        )
        job_postings_by_same_job_key: defaultdict[str, list[CollectedJobPosting]] = defaultdict(
            list
        )
        for job_posting in every_job_posting:
            job_postings_by_same_job_key[job_posting.same_job_key].append(job_posting)
        return [
            replace(
                job_posting,
                possible_duplicates=[
                    PossibleDuplicate(other.unique_key, other.application_status)
                    for other in job_postings_by_same_job_key[job_posting.same_job_key]
                    if other.unique_key != job_posting.unique_key
                ],
            )
            for job_posting in job_postings
        ]
