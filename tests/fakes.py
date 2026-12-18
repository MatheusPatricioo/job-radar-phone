"""Test doubles for the application ports: no network, no chat, no files."""

from dataclasses import replace
from datetime import datetime

from job_radar_phone.application.ports.application_sending_agent import (
    AgentFailureReason,
    ApplicationSendingAgentFailedError,
)
from job_radar_phone.application.ports.job_posting_notifier import JobPostingNotificationError
from job_radar_phone.application.ports.job_site_collector import JobSiteUnavailableError
from job_radar_phone.domain.collected_job_posting import (
    AgentDecision,
    ApplicationStatus,
    CollectedJobPosting,
)
from job_radar_phone.domain.job_posting import JobPosting


class FakeJobSiteCollector:
    def __init__(self, job_site_name: str, job_postings_listed_on_site: list[JobPosting]) -> None:
        self._job_site_name = job_site_name
        self._job_postings_listed_on_site = job_postings_listed_on_site

    @property
    def job_site_name(self) -> str:
        return self._job_site_name

    def collect_job_postings(self) -> list[JobPosting]:
        return list(self._job_postings_listed_on_site)


class UnavailableJobSiteCollector:
    @property
    def job_site_name(self) -> str:
        return "unavailable-jobs"

    def collect_job_postings(self) -> list[JobPosting]:
        raise JobSiteUnavailableError("the site did not answer")


class InMemorySeenJobPostingRepository:
    def __init__(self) -> None:
        self.seen_unique_keys: set[str] = set()

    def was_already_seen(self, job_posting: JobPosting) -> bool:
        return job_posting.unique_key in self.seen_unique_keys

    def remember_as_seen(self, job_posting: JobPosting) -> None:
        self.seen_unique_keys.add(job_posting.unique_key)


class RecordingJobPostingNotifier:
    def __init__(self) -> None:
        self.notified_job_postings: list[JobPosting] = []

    def notify_about_new_job_posting(self, job_posting: JobPosting) -> None:
        self.notified_job_postings.append(job_posting)


class FailingJobPostingNotifier:
    """Like a chat that is unreachable: every notification fails."""

    def notify_about_new_job_posting(self, job_posting: JobPosting) -> None:
        raise JobPostingNotificationError("chat unreachable")


class InMemoryCollectedJobPostingRepository:
    def __init__(self, collected_job_postings: list[CollectedJobPosting]) -> None:
        self.collected_job_postings_by_key = {
            posting.unique_key: posting for posting in collected_job_postings
        }

    def list_collected_job_postings(
        self, application_status: ApplicationStatus | None, collected_since: datetime | None
    ) -> list[CollectedJobPosting]:
        return [
            posting
            for posting in self.collected_job_postings_by_key.values()
            if application_status in (None, posting.application_status)
            and (collected_since is None or posting.first_seen_at >= collected_since)
        ]

    def find_collected_job_posting(self, unique_key: str) -> CollectedJobPosting | None:
        return self.collected_job_postings_by_key.get(unique_key)

    def record_agent_decision(
        self, unique_key: str, agent_decision: AgentDecision, decided_at: datetime
    ) -> bool:
        current_job_posting = self.collected_job_postings_by_key.get(unique_key)
        if current_job_posting is None:
            return False
        if current_job_posting.application_status == ApplicationStatus.APPLIED:
            return False
        self.collected_job_postings_by_key[unique_key] = replace(
            self.collected_job_postings_by_key[unique_key],
            application_status=agent_decision.application_status,
            agent_note=agent_decision.note,
            status_updated_at=decided_at,
        )
        return True


class FixedApplicationBaseTextSource:
    def __init__(self, application_base_text: str | None) -> None:
        self._application_base_text = application_base_text

    def read_application_base_text(self) -> str | None:
        return self._application_base_text


class FinishingApplicationSendingAgent:
    def __init__(self, agent_name: str) -> None:
        self._agent_name = agent_name
        self.rounds_run = 0

    @property
    def agent_name(self) -> str:
        return self._agent_name

    def run_application_round(self) -> None:
        self.rounds_run += 1


class FailingApplicationSendingAgent:
    def __init__(self, agent_name: str, failure_reason: AgentFailureReason) -> None:
        self._agent_name = agent_name
        self._failure_reason = failure_reason

    @property
    def agent_name(self) -> str:
        return self._agent_name

    def run_application_round(self) -> None:
        raise ApplicationSendingAgentFailedError(self._failure_reason, "fake failure")


class CrashingApplicationSendingAgent:
    """Like an adapter with a bug: raises something no adapter should."""

    @property
    def agent_name(self) -> str:
        return "crashing-agent"

    def run_application_round(self) -> None:
        raise RuntimeError("adapter bug")


class RepositoryThatRefusesEveryDecision(InMemoryCollectedJobPostingRepository):
    """Like a posting applied to by another run between the check and the write."""

    def record_agent_decision(
        self, unique_key: str, agent_decision: AgentDecision, decided_at: datetime
    ) -> bool:
        return False
