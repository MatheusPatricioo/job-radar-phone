"""Which collected job postings are kept: location, recency and exclusions. No external
dependencies. Words are compared without accents or letter case, as whole words, so
"senior" also catches "Sênior" but "lead" does not catch "leadership"."""

import re
import unicodedata
from dataclasses import dataclass
from datetime import datetime, timedelta

from job_radar_phone.domain.job_posting import JobPosting


def text_without_accents_in_lower_case(text: str) -> str:
    decomposed_text = unicodedata.normalize("NFKD", text)
    return "".join(
        character for character in decomposed_text if not unicodedata.combining(character)
    ).lower()


def mentions_any_whole_word(text: str, words: tuple[str, ...]) -> bool:
    comparable_text = text_without_accents_in_lower_case(text)
    return any(
        re.search(rf"\b{re.escape(text_without_accents_in_lower_case(word))}\b", comparable_text)
        for word in words
    )


@dataclass(frozen=True)
class JobFilterRules:
    cities_accepted_for_on_site_or_hybrid_work: tuple[str, ...]
    """Remote postings are always accepted; any other one must be in one of these cities."""
    maximum_posting_age: timedelta
    title_words_that_exclude_the_posting: tuple[str, ...] = ()
    company_names_that_exclude_the_posting: tuple[str, ...] = ()
    front_end_title_words: tuple[str, ...] = ()
    """A title with one of these is front-end only, unless it also has one of the next words."""
    full_stack_or_back_end_title_words: tuple[str, ...] = ()

    def accepts(self, job_posting: JobPosting, current_time: datetime) -> bool:
        return (
            self.is_recent_enough(job_posting, current_time)
            and self.is_remote_or_in_an_accepted_city(job_posting)
            and not mentions_any_whole_word(
                job_posting.title, self.title_words_that_exclude_the_posting
            )
            and not mentions_any_whole_word(
                job_posting.company_name, self.company_names_that_exclude_the_posting
            )
            and not self.is_front_end_only(job_posting)
        )

    def is_recent_enough(self, job_posting: JobPosting, current_time: datetime) -> bool:
        """A posting with no publication date cannot be shown to be recent, so it is dropped."""
        if job_posting.published_at is None:
            return False
        return current_time - job_posting.published_at <= self.maximum_posting_age

    def is_remote_or_in_an_accepted_city(self, job_posting: JobPosting) -> bool:
        if job_posting.is_remote:
            return True
        accepted_cities = {
            text_without_accents_in_lower_case(city)
            for city in self.cities_accepted_for_on_site_or_hybrid_work
        }
        return text_without_accents_in_lower_case(job_posting.city.strip()) in accepted_cities

    def is_front_end_only(self, job_posting: JobPosting) -> bool:
        return mentions_any_whole_word(
            job_posting.title, self.front_end_title_words
        ) and not mentions_any_whole_word(
            job_posting.title, self.full_stack_or_back_end_title_words
        )
