"""Runs one collection and prints what passed the filters, until the chat bot exists.

    python -m job_radar_phone.collect_job_postings_once [--history PATH]

Without --history it keeps nothing between runs (an in-memory database)."""

import argparse
import logging

from job_radar_phone.application.collect_new_job_postings import CollectNewJobPostings
from job_radar_phone.domain.job_posting import JobPosting
from job_radar_phone.infrastructure.job_collection_settings_file import (
    read_job_collection_settings,
)
from job_radar_phone.infrastructure.job_site_collectors.gupy_job_site_collector import (
    GupyJobSiteCollector,
)
from job_radar_phone.infrastructure.sqlite_seen_job_posting_repository import (
    SqliteSeenJobPostingRepository,
)


class PrintingJobPostingNotifier:
    def notify_about_new_job_posting(self, job_posting: JobPosting) -> None:
        published_on = job_posting.published_at.date() if job_posting.published_at else "?"
        print(f"- {job_posting.title} | {job_posting.company_name} | {job_posting.location}")
        print(f"  {published_on} {job_posting.url}")


def main() -> None:
    argument_parser = argparse.ArgumentParser(description=__doc__)
    argument_parser.add_argument(
        "--history", default=":memory:", help="SQLite file of seen postings"
    )
    arguments = argument_parser.parse_args()
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s %(message)s")

    settings = read_job_collection_settings()
    seen_job_posting_repository = SqliteSeenJobPostingRepository(arguments.history)
    collect_new_job_postings = CollectNewJobPostings(
        job_site_collectors=[GupyJobSiteCollector(term) for term in settings.search_terms],
        job_filter_rules=settings.job_filter_rules,
        seen_job_posting_repository=seen_job_posting_repository,
        job_posting_notifier=PrintingJobPostingNotifier(),
    )
    report = collect_new_job_postings.run()
    seen_job_posting_repository.close()
    print(f"{len(report.new_matching_job_postings)} new posting(s) passed the filters.")
    for unavailable_job_site_name in report.unavailable_job_site_names:
        print(f"Unavailable: {unavailable_job_site_name}")


if __name__ == "__main__":
    main()
