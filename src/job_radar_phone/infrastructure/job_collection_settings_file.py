"""Reads config/job_collection_settings.toml: the search terms and the filter rules."""

import tomllib
from dataclasses import dataclass
from datetime import timedelta
from pathlib import Path

from job_radar_phone.domain.job_filter_rules import JobFilterRules

DEFAULT_SETTINGS_PATH = Path(__file__).parents[3] / "config" / "job_collection_settings.toml"


@dataclass(frozen=True)
class JobCollectionSettings:
    search_terms: tuple[str, ...]
    job_filter_rules: JobFilterRules


def read_job_collection_settings(
    settings_path: Path = DEFAULT_SETTINGS_PATH,
) -> JobCollectionSettings:
    return job_collection_settings_from_toml(settings_path.read_text(encoding="utf-8"))


def job_collection_settings_from_toml(settings_text: str) -> JobCollectionSettings:
    """Raises KeyError when a section or value is missing, so a typo is never silently ignored."""
    settings = tomllib.loads(settings_text)
    return JobCollectionSettings(
        search_terms=tuple(settings["search_terms"]),
        job_filter_rules=JobFilterRules(
            cities_accepted_for_on_site_or_hybrid_work=tuple(
                settings["location"]["cities_accepted_for_on_site_or_hybrid_work"]
            ),
            maximum_posting_age=timedelta(
                hours=settings["recency"]["maximum_posting_age_in_hours"]
            ),
            title_words_that_exclude_the_posting=tuple(settings["exclusions"]["title_words"]),
            company_names_that_exclude_the_posting=tuple(
                settings["exclusions"]["company_names"]
            ),
            front_end_title_words=tuple(settings["front_end_only"]["front_end_title_words"]),
            full_stack_or_back_end_title_words=tuple(
                settings["front_end_only"]["full_stack_or_back_end_title_words"]
            ),
        ),
    )
