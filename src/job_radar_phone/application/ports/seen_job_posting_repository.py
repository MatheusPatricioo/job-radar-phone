"""Remembers which job postings were already handled, so each one is reported only once."""

from typing import Protocol

from job_radar_phone.domain.job_posting import JobPosting


class SeenJobPostingRepository(Protocol):
    def was_already_seen(self, job_posting: JobPosting) -> bool: ...

    def remember_as_seen(self, job_posting: JobPosting) -> None: ...
