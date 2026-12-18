"""A job posting as it was found on a job site. No external dependencies."""

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class JobPosting:
    source_site_name: str
    """The job site it came from, like "gupy"."""
    id_on_source_site: str
    """The posting's own id on that site: together with the site, it identifies the posting."""
    title: str
    company_name: str
    location: str
    """For people to read, like "Belo Horizonte, Minas Gerais" or "remote"."""
    url: str
    description: str
    is_remote: bool
    city: str = ""
    """The city of the office, "" when the site does not say."""
    published_at: datetime | None = None
    """With a time zone; None when the site does not say."""

    @property
    def unique_key(self) -> str:
        """The same posting collected twice has the same key, so it is only reported once."""
        return f"{self.source_site_name}:{self.id_on_source_site}"
