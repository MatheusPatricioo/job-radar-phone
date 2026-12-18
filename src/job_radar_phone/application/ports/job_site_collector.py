"""The Strategy every job site follows: one collector per site, all used the same way."""

from typing import Protocol

from job_radar_phone.domain.job_posting import JobPosting


class JobSiteCollector(Protocol):
    @property
    def job_site_name(self) -> str: ...

    def collect_job_postings(self) -> list[JobPosting]:
        """The postings currently listed on the site. Raises JobSiteUnavailableError when the
        site cannot be read, so one broken site does not stop the others."""
        ...


class JobSiteUnavailableError(Exception):
    """A job site could not be reached or its answer could not be read."""
