"""JobSiteCollector for Gupy (portal.gupy.io), through the same public job search its portal
uses: no login. The collector only reads postings; it never applies to any of them."""

import json
import urllib.parse
import urllib.request
from collections.abc import Callable
from datetime import datetime
from typing import Any

from job_radar_phone.application.ports.job_site_collector import JobSiteUnavailableError
from job_radar_phone.domain.job_posting import JobPosting

GUPY_JOB_SEARCH_URL = "https://portal.gupy.io/api/job-search/jobs"
GUPY_JOB_SITE_NAME = "gupy"
POSTINGS_PER_PAGE = 50
MOST_PAGES_PER_COLLECTION = 4
"""At most 200 postings per search term in one collection: kind to the site and to the phone."""
REQUEST_TIMEOUT_SECONDS = 20
USER_AGENT = "job-radar-phone/0.1 (personal job alert, read only)"

JsonFetcher = Callable[[str], Any]


def fetch_json_over_https(url: str) -> Any:
    if not url.startswith("https://"):
        raise ValueError("only https URLs are fetched")
    request = urllib.request.Request(  # noqa: S310 - the scheme is checked above
        url, headers={"User-Agent": USER_AGENT}
    )
    with urllib.request.urlopen(  # noqa: S310 - the scheme is checked above
        request, timeout=REQUEST_TIMEOUT_SECONDS
    ) as response:
        return json.load(response)


class GupyJobSiteCollector:
    def __init__(self, search_term: str, fetch_json: JsonFetcher = fetch_json_over_https) -> None:
        self._search_term = search_term
        self._fetch_json = fetch_json

    @property
    def job_site_name(self) -> str:
        return GUPY_JOB_SITE_NAME

    def collect_job_postings(self) -> list[JobPosting]:
        collected_job_postings: list[JobPosting] = []
        try:
            for page_number in range(MOST_PAGES_PER_COLLECTION):
                page = self._fetch_search_page(offset=page_number * POSTINGS_PER_PAGE)
                collected_job_postings.extend(
                    self._job_posting_from(gupy_job) for gupy_job in page["data"]
                )
                if not page["data"] or len(collected_job_postings) >= page["pagination"]["total"]:
                    break
        # A network error, or an answer in a shape this collector does not know any more.
        except (OSError, ValueError, KeyError, TypeError) as reading_error:
            raise JobSiteUnavailableError(f"Gupy job search failed: {reading_error!r}") from None
        return collected_job_postings

    def _fetch_search_page(self, offset: int) -> dict[str, Any]:
        query = urllib.parse.urlencode(
            {"jobName": self._search_term, "limit": POSTINGS_PER_PAGE, "offset": offset}
        )
        page: dict[str, Any] = self._fetch_json(f"{GUPY_JOB_SEARCH_URL}?{query}")
        return page

    @staticmethod
    def _job_posting_from(gupy_job: dict[str, Any]) -> JobPosting:
        workplace_type = gupy_job.get("workplaceType") or "unknown"
        city_and_state = ", ".join(
            place for place in (gupy_job.get("city"), gupy_job.get("state")) if place
        )
        return JobPosting(
            source_site_name=GUPY_JOB_SITE_NAME,
            id_on_source_site=str(gupy_job["id"]),
            title=gupy_job["name"],
            company_name=gupy_job.get("careerPageName") or "",
            location=city_and_state or workplace_type,
            url=gupy_job["jobUrl"],
            description=gupy_job.get("description") or "",
            is_remote=workplace_type == "remote",
            city=gupy_job.get("city") or "",
            published_at=_published_at_from(gupy_job.get("publishedDate")),
        )


def _published_at_from(gupy_published_date: str | None) -> datetime | None:
    """Gupy sends ISO 8601 in UTC, like "2026-12-11T12:30:44.381Z"."""
    if not gupy_published_date:
        return None
    return datetime.fromisoformat(gupy_published_date)
