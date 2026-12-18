"""Tells the owner about a new matching job posting. The chat bot implements it."""

from typing import Protocol

from job_radar_phone.domain.job_posting import JobPosting


class JobPostingNotifier(Protocol):
    def notify_about_new_job_posting(self, job_posting: JobPosting) -> None: ...
