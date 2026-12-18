from typing import Any

import pytest

from job_radar_phone.application.ports.job_posting_notifier import JobPostingNotificationError
from job_radar_phone.domain.job_posting import JobPosting
from job_radar_phone.infrastructure.telegram_job_posting_notifier import (
    TelegramJobPostingNotifier,
    job_posting_message_text,
)
from tests.conftest import JobPostingFactory

OWNER_CHAT_ID = 123456789


class RecordingTelegramMethodCaller:
    """Stands in for the Bot API: records each call and gives a fixed answer."""

    def __init__(self, answer: dict[str, Any]) -> None:
        self.answer = answer
        self.calls: list[tuple[str, dict[str, Any]]] = []

    def __call__(self, method_name: str, parameters: dict[str, Any]) -> dict[str, Any]:
        self.calls.append((method_name, parameters))
        return self.answer


@pytest.fixture
def telegram_that_accepts() -> RecordingTelegramMethodCaller:
    return RecordingTelegramMethodCaller({"ok": True, "result": {"message_id": 1}})


@pytest.fixture
def remote_posting(make_job_posting: JobPostingFactory) -> JobPosting:
    return make_job_posting(title="Back-end <Pleno> & Python", is_remote=True)


def test_message_goes_only_to_the_owner_chat(
    telegram_that_accepts: RecordingTelegramMethodCaller, remote_posting: JobPosting
) -> None:
    TelegramJobPostingNotifier(telegram_that_accepts, OWNER_CHAT_ID).notify_about_new_job_posting(
        remote_posting
    )

    method_name, parameters = telegram_that_accepts.calls[0]
    assert (method_name, parameters["chat_id"]) == ("sendMessage", OWNER_CHAT_ID)


def test_refused_message_raises_so_the_posting_is_retried(remote_posting: JobPosting) -> None:
    telegram_that_refuses = RecordingTelegramMethodCaller(
        {"ok": False, "description": "Forbidden: bot was blocked by the user"}
    )
    notifier = TelegramJobPostingNotifier(telegram_that_refuses, OWNER_CHAT_ID)

    with pytest.raises(JobPostingNotificationError):
        notifier.notify_about_new_job_posting(remote_posting)


def test_message_shows_remote_instead_of_the_city(remote_posting: JobPosting) -> None:
    assert "Remoto" in job_posting_message_text(remote_posting)


def test_message_shows_the_city_of_an_on_site_posting(make_job_posting: JobPostingFactory) -> None:
    on_site_posting = make_job_posting(location="Contagem, Minas Gerais")

    assert "Contagem, Minas Gerais" in job_posting_message_text(on_site_posting)


def test_message_carries_the_link_to_apply_by_hand(remote_posting: JobPosting) -> None:
    assert remote_posting.url in job_posting_message_text(remote_posting)


def test_title_characters_are_escaped_for_telegram_html(remote_posting: JobPosting) -> None:
    assert "<b>Back-end &lt;Pleno&gt; &amp; Python</b>" in job_posting_message_text(remote_posting)
