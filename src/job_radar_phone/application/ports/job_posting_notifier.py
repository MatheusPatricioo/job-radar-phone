"""Tells the owner about a new matching job posting. The chat bot implements it."""

from typing import Protocol

from job_radar_phone.domain.job_posting import JobPosting


class JobPostingNotifier(Protocol):
    def notify_about_new_job_posting(self, job_posting: JobPosting) -> None:
        """Raises JobPostingNotificationError when the owner could not be told."""
        ...


class JobPostingNotificationError(Exception):
    """The notification did not reach the owner: the posting is tried again next run."""
