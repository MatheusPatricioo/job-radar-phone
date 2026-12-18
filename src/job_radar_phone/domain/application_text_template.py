"""The owner's base application text is a template: placeholders like {company_name} are
filled from each posting, so no application goes out with another company's name."""

import re

from job_radar_phone.domain.collected_job_posting import CollectedJobPosting


class UnfillablePlaceholderError(ValueError):
    """The base text has a placeholder this posting cannot fill: nothing is sent with a gap
    or with another company's details."""


_PLACEHOLDER_PATTERN = re.compile(r"\{(\w+)\}")


def application_text_for(
    application_base_text: str, collected_job_posting: CollectedJobPosting
) -> str:
    """Fills {company_name}, {job_title}, {job_link} and {location} with this posting's
    details. Any other single word in braces is an error; other braces stay as written."""
    placeholder_values = {
        "company_name": collected_job_posting.company_name,
        "job_title": collected_job_posting.title,
        "job_link": collected_job_posting.url,
        "location": collected_job_posting.location,
    }

    def filled_placeholder(placeholder_match: re.Match[str]) -> str:
        placeholder_name = placeholder_match.group(1)
        if placeholder_name not in placeholder_values:
            raise UnfillablePlaceholderError(f"unknown placeholder {{{placeholder_name}}}")
        placeholder_value = placeholder_values[placeholder_name].strip()
        if not placeholder_value:
            raise UnfillablePlaceholderError(
                f"this posting has no value for {{{placeholder_name}}}"
            )
        return placeholder_value

    return _PLACEHOLDER_PATTERN.sub(filled_placeholder, application_base_text)
