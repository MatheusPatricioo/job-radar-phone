"""The main use case: collect from every job site, keep the postings that pass the filter
rules and were never seen before, remember them and notify the owner about each one."""

import logging
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime

from job_radar_phone.application.ports.job_posting_notifier import (
    JobPostingNotificationError,
    JobPostingNotifier,
)
from job_radar_phone.application.ports.job_site_collector import (
    JobSiteCollector,
    JobSiteUnavailableError,
)
from job_radar_phone.application.ports.seen_job_posting_repository import (
    SeenJobPostingRepository,
)
from job_radar_phone.domain.job_filter_rules import JobFilterRules
from job_radar_phone.domain.job_posting import JobPosting

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class CollectionReport:
    new_matching_job_postings: list[JobPosting] = field(default_factory=list)
    unavailable_job_site_names: list[str] = field(default_factory=list)
    job_postings_not_delivered: list[JobPosting] = field(default_factory=list)
    """Not remembered as seen, so the next run tries to deliver them again."""


class CollectNewJobPostings:
    def __init__(
        self,
        job_site_collectors: list[JobSiteCollector],
        job_filter_rules: JobFilterRules,
        seen_job_posting_repository: SeenJobPostingRepository,
        job_posting_notifier: JobPostingNotifier,
        current_time_provider: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._job_site_collectors = job_site_collectors
        self._job_filter_rules = job_filter_rules
        self._seen_job_posting_repository = seen_job_posting_repository
        self._job_posting_notifier = job_posting_notifier
        self._current_time_provider = current_time_provider

    def run(self) -> CollectionReport:
        report = CollectionReport()
        current_time = self._current_time_provider()
        for job_site_collector in self._job_site_collectors:
            try:
                collected_job_postings = job_site_collector.collect_job_postings()
            except JobSiteUnavailableError:
                logger.warning("Job site unavailable: %s", job_site_collector.job_site_name)
                report.unavailable_job_site_names.append(job_site_collector.job_site_name)
                continue
            for job_posting in collected_job_postings:
                if self._is_new_and_matching(job_posting, current_time):
                    self._notify_then_remember(job_posting, report)
        return report

    def _notify_then_remember(self, job_posting: JobPosting, report: CollectionReport) -> None:
        """Remembered only once delivered: a failed message is retried, never lost."""
        try:
            self._job_posting_notifier.notify_about_new_job_posting(job_posting)
        except JobPostingNotificationError:
            logger.warning("Could not deliver %s", job_posting.unique_key, exc_info=True)
            report.job_postings_not_delivered.append(job_posting)
            return
        self._seen_job_posting_repository.remember_as_seen(job_posting)
        report.new_matching_job_postings.append(job_posting)

    def _is_new_and_matching(self, job_posting: JobPosting, current_time: datetime) -> bool:
        return self._job_filter_rules.accepts(
            job_posting, current_time
        ) and not self._seen_job_posting_repository.was_already_seen(job_posting)
