"""Test doubles for the application ports: no network, no chat, no files."""

from job_radar_phone.application.ports.job_posting_notifier import JobPostingNotificationError
from job_radar_phone.application.ports.job_site_collector import JobSiteUnavailableError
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
