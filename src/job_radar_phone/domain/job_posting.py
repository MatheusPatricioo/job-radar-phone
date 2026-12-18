"""A job posting as it was found on a job site. No external dependencies."""

from dataclasses import dataclass


@dataclass(frozen=True)
class JobPosting:
    source_site_name: str
    """The job site it came from, like "remotive"."""
    id_on_source_site: str
    """The posting's own id on that site: together with the site, it identifies the posting."""
    title: str
    company_name: str
    location: str
    url: str
    description: str
    is_remote: bool

    @property
    def unique_key(self) -> str:
        """The same posting collected twice has the same key, so it is only reported once."""
        return f"{self.source_site_name}:{self.id_on_source_site}"

    def searchable_text(self) -> str:
        """Title, company, location and description in lower case, for keyword matching."""
        return " ".join(
            (self.title, self.company_name, self.location, self.description)
        ).lower()
