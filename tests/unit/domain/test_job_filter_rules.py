from datetime import timedelta

import pytest

from job_radar_phone.domain.job_filter_rules import JobFilterRules
from tests.conftest import CURRENT_TIME, JobPostingFactory


@pytest.fixture
def rules() -> JobFilterRules:
    return JobFilterRules(
        cities_accepted_for_on_site_or_hybrid_work=("Belo Horizonte", "Contagem"),
        maximum_posting_age=timedelta(hours=72),
        title_words_that_exclude_the_posting=("sênior", "lead", "suporte"),
        company_names_that_exclude_the_posting=("For People",),
        front_end_title_words=("front-end", "frontend"),
        full_stack_or_back_end_title_words=("full stack", "back-end"),
    )


def test_recent_back_end_posting_in_belo_horizonte_is_accepted(
    rules: JobFilterRules, make_job_posting: JobPostingFactory
) -> None:
    assert rules.accepts(make_job_posting(), CURRENT_TIME)


# Location


def test_remote_posting_from_any_city_is_accepted(
    rules: JobFilterRules, make_job_posting: JobPostingFactory
) -> None:
    assert rules.accepts(make_job_posting(is_remote=True, city="Recife"), CURRENT_TIME)


def test_on_site_posting_in_another_metropolitan_city_is_accepted(
    rules: JobFilterRules, make_job_posting: JobPostingFactory
) -> None:
    assert rules.accepts(make_job_posting(city="Contagem"), CURRENT_TIME)


def test_city_with_surrounding_spaces_is_still_accepted(
    rules: JobFilterRules, make_job_posting: JobPostingFactory
) -> None:
    assert rules.accepts(make_job_posting(city=" Contagem "), CURRENT_TIME)


def test_on_site_posting_outside_the_accepted_cities_is_rejected(
    rules: JobFilterRules, make_job_posting: JobPostingFactory
) -> None:
    assert not rules.accepts(make_job_posting(city="São Paulo"), CURRENT_TIME)


def test_on_site_posting_without_a_city_is_rejected(
    rules: JobFilterRules, make_job_posting: JobPostingFactory
) -> None:
    assert not rules.accepts(make_job_posting(city=""), CURRENT_TIME)


def test_city_comparison_ignores_accents_and_letter_case(
    rules: JobFilterRules, make_job_posting: JobPostingFactory
) -> None:
    assert rules.accepts(make_job_posting(city="BELO HORIZONTE"), CURRENT_TIME)


# Recency


def test_posting_exactly_at_the_maximum_age_is_accepted(
    rules: JobFilterRules, make_job_posting: JobPostingFactory
) -> None:
    posting = make_job_posting(published_at=CURRENT_TIME - timedelta(hours=72))

    assert rules.accepts(posting, CURRENT_TIME)


def test_posting_older_than_the_maximum_age_is_rejected(
    rules: JobFilterRules, make_job_posting: JobPostingFactory
) -> None:
    posting = make_job_posting(published_at=CURRENT_TIME - timedelta(hours=73))

    assert not rules.accepts(posting, CURRENT_TIME)


def test_posting_without_a_publication_date_is_rejected(
    rules: JobFilterRules, make_job_posting: JobPostingFactory
) -> None:
    assert not rules.accepts(make_job_posting(published_at=None), CURRENT_TIME)


# Exclusions


def test_title_with_an_excluded_word_is_rejected(
    rules: JobFilterRules, make_job_posting: JobPostingFactory
) -> None:
    assert not rules.accepts(make_job_posting(title="Tech Lead Back-end"), CURRENT_TIME)


def test_excluded_word_matches_without_its_accent(
    rules: JobFilterRules, make_job_posting: JobPostingFactory
) -> None:
    assert not rules.accepts(make_job_posting(title="Desenvolvedor Senior"), CURRENT_TIME)


def test_excluded_word_inside_a_longer_word_does_not_reject(
    rules: JobFilterRules, make_job_posting: JobPostingFactory
) -> None:
    assert rules.accepts(make_job_posting(title="Back-end Leadership Platform"), CURRENT_TIME)


def test_excluded_company_is_rejected(
    rules: JobFilterRules, make_job_posting: JobPostingFactory
) -> None:
    posting = make_job_posting(company_name="For People Consultoria")

    assert not rules.accepts(posting, CURRENT_TIME)


# Front-end only


def test_front_end_only_title_is_rejected(
    rules: JobFilterRules, make_job_posting: JobPostingFactory
) -> None:
    assert not rules.accepts(make_job_posting(title="Desenvolvedor Front-end"), CURRENT_TIME)


def test_title_with_front_end_and_full_stack_is_accepted(
    rules: JobFilterRules, make_job_posting: JobPostingFactory
) -> None:
    posting = make_job_posting(title="Desenvolvedor Full Stack (front-end e APIs)")

    assert rules.accepts(posting, CURRENT_TIME)
