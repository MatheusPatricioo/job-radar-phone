from datetime import timedelta

import pytest

from job_radar_phone.infrastructure.job_collection_settings_file import (
    JobCollectionSettings,
    job_collection_settings_from_toml,
    read_job_collection_settings,
)

COMPLETE_SETTINGS_TEXT = """
search_terms = ["desenvolvedor back-end pleno"]

[location]
cities_accepted_for_on_site_or_hybrid_work = ["Belo Horizonte"]

[recency]
maximum_posting_age_in_hours = 72

[exclusions]
title_words = ["sênior"]
company_names = ["For People"]

[front_end_only]
front_end_title_words = ["front-end"]
full_stack_or_back_end_title_words = ["full stack"]
"""


@pytest.fixture
def settings() -> JobCollectionSettings:
    return job_collection_settings_from_toml(COMPLETE_SETTINGS_TEXT)


def test_search_terms_are_read(settings: JobCollectionSettings) -> None:
    assert settings.search_terms == ("desenvolvedor back-end pleno",)


def test_maximum_age_in_hours_becomes_a_duration(settings: JobCollectionSettings) -> None:
    assert settings.job_filter_rules.maximum_posting_age == timedelta(hours=72)


def test_excluded_company_names_are_read(settings: JobCollectionSettings) -> None:
    assert settings.job_filter_rules.company_names_that_exclude_the_posting == ("For People",)


def test_missing_section_is_an_error_instead_of_an_empty_filter() -> None:
    settings_without_exclusions = COMPLETE_SETTINGS_TEXT.replace("[exclusions]", "[typo]")

    with pytest.raises(KeyError):
        job_collection_settings_from_toml(settings_without_exclusions)


def test_project_settings_file_is_complete() -> None:
    assert read_job_collection_settings().search_terms


def test_project_settings_file_has_no_repeated_search_term() -> None:
    search_terms = read_job_collection_settings().search_terms

    assert len(search_terms) == len(set(search_terms))
