"""Which job postings are worth a notification. No external dependencies."""

from dataclasses import dataclass, field

from job_radar_phone.domain.job_posting import JobPosting


@dataclass(frozen=True)
class JobFilterRules:
    keywords_of_which_one_is_required: tuple[str, ...] = field(default_factory=tuple)
    """A posting must mention at least one of these (empty: no requirement)."""
    keywords_that_exclude_the_posting: tuple[str, ...] = field(default_factory=tuple)
    """A posting that mentions any of these is dropped, like "senior" or "on-site"."""
    accepts_only_remote_postings: bool = False

    def accepts(self, job_posting: JobPosting) -> bool:
        searchable_text = job_posting.searchable_text()
        if self.accepts_only_remote_postings and not job_posting.is_remote:
            return False
        if any(
            keyword.lower() in searchable_text for keyword in self.keywords_that_exclude_the_posting
        ):
            return False
        if not self.keywords_of_which_one_is_required:
            return True
        return any(
            keyword.lower() in searchable_text for keyword in self.keywords_of_which_one_is_required
        )
