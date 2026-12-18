from job_radar_phone.domain.job_filter_rules import JobFilterRules
from tests.conftest import JobPostingFactory


def test_rules_without_conditions_accept_any_posting(make_job_posting: JobPostingFactory) -> None:
    assert JobFilterRules().accepts(make_job_posting())


def test_posting_mentioning_a_required_keyword_is_accepted(
    make_job_posting: JobPostingFactory,
) -> None:
    rules = JobFilterRules(keywords_of_which_one_is_required=("django", "python"))

    assert rules.accepts(make_job_posting())


def test_posting_mentioning_no_required_keyword_is_rejected(
    make_job_posting: JobPostingFactory,
) -> None:
    rules = JobFilterRules(keywords_of_which_one_is_required=("php", "laravel"))

    assert not rules.accepts(make_job_posting())


def test_keyword_matching_ignores_letter_case(make_job_posting: JobPostingFactory) -> None:
    rules = JobFilterRules(keywords_of_which_one_is_required=("PYTHON",))

    assert rules.accepts(make_job_posting(title="python developer"))


def test_posting_mentioning_an_excluding_keyword_is_rejected(
    make_job_posting: JobPostingFactory,
) -> None:
    rules = JobFilterRules(
        keywords_of_which_one_is_required=("python",),
        keywords_that_exclude_the_posting=("senior",),
    )

    assert not rules.accepts(make_job_posting(title="Senior Python Developer"))


def test_on_site_posting_is_rejected_when_only_remote_is_accepted(
    make_job_posting: JobPostingFactory,
) -> None:
    rules = JobFilterRules(accepts_only_remote_postings=True)

    assert not rules.accepts(make_job_posting(is_remote=False))
