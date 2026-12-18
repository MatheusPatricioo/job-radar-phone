from tests.conftest import JobPostingFactory


def test_unique_key_combines_the_site_and_the_id_on_that_site(
    make_job_posting: JobPostingFactory,
) -> None:
    job_posting = make_job_posting(source_site_name="remotive", id_on_source_site="42")

    assert job_posting.unique_key == "remotive:42"


def test_same_id_on_different_sites_gives_different_unique_keys(
    make_job_posting: JobPostingFactory,
) -> None:
    posting_on_first_site = make_job_posting(source_site_name="remotive", id_on_source_site="42")
    posting_on_second_site = make_job_posting(
        source_site_name="weworkremotely", id_on_source_site="42"
    )

    assert posting_on_first_site.unique_key != posting_on_second_site.unique_key
