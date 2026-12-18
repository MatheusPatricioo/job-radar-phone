"""JobPostingNotifier on Telegram: each new posting becomes one message to the owner's chat,
and only to that chat. It only tells; applying to the job is always done by a person.
The token is read from a file outside the repository and never logged."""

import html
import json
import urllib.error
import urllib.request
from collections.abc import Callable
from pathlib import Path
from typing import Any

from job_radar_phone.application.ports.job_posting_notifier import JobPostingNotificationError
from job_radar_phone.domain.job_posting import JobPosting

TELEGRAM_API_URL = "https://api.telegram.org"
REQUEST_TIMEOUT_SECONDS = 20
DEFAULT_SECRETS_FOLDER = Path.home() / ".config" / "job-radar-phone"

TelegramMethodCaller = Callable[[str, dict[str, Any]], dict[str, Any]]
"""Calls one Bot API method, like "sendMessage", with its parameters; returns the JSON answer."""


def telegram_method_caller_for(bot_token: str) -> TelegramMethodCaller:
    def call_telegram_method(method_name: str, parameters: dict[str, Any]) -> dict[str, Any]:
        request = urllib.request.Request(  # noqa: S310 - fixed https TELEGRAM_API_URL
            f"{TELEGRAM_API_URL}/bot{bot_token}/{method_name}",
            data=json.dumps(parameters).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(  # noqa: S310 - fixed https TELEGRAM_API_URL
                request, timeout=REQUEST_TIMEOUT_SECONDS
            ) as response:
                answer: dict[str, Any] = json.load(response)
        except urllib.error.HTTPError as refused_request:
            # The exception text would carry the URL, and the URL carries the token.
            raise JobPostingNotificationError(
                f"Telegram refused {method_name}: HTTP {refused_request.code}"
            ) from None
        except (OSError, ValueError) as network_error:
            raise JobPostingNotificationError(
                f"Telegram unreachable for {method_name}: {type(network_error).__name__}"
            ) from None
        return answer

    return call_telegram_method


def job_posting_message_text(job_posting: JobPosting) -> str:
    """The message, in Portuguese, in Telegram's HTML mode: every value is escaped."""
    where = "Remoto" if job_posting.is_remote else job_posting.location
    published_on = (
        job_posting.published_at.strftime("%d/%m/%Y") if job_posting.published_at else "sem data"
    )
    return "\n".join(
        (
            f"<b>{html.escape(job_posting.title)}</b>",
            html.escape(job_posting.company_name),
            f"{html.escape(where)} · publicada em {published_on}",
            html.escape(job_posting.url),
        )
    )


class TelegramJobPostingNotifier:
    def __init__(self, call_telegram_method: TelegramMethodCaller, owner_chat_id: int) -> None:
        self._call_telegram_method = call_telegram_method
        self._owner_chat_id = owner_chat_id

    @classmethod
    def from_secrets_folder(
        cls, secrets_folder: Path = DEFAULT_SECRETS_FOLDER
    ) -> "TelegramJobPostingNotifier":
        """Reads telegram_bot_token and telegram_owner_chat_id from the folder (mode 600)."""
        bot_token = (secrets_folder / "telegram_bot_token").read_text(encoding="utf-8").strip()
        owner_chat_id = int(
            (secrets_folder / "telegram_owner_chat_id").read_text(encoding="utf-8").strip()
        )
        return cls(telegram_method_caller_for(bot_token), owner_chat_id)

    def notify_about_new_job_posting(self, job_posting: JobPosting) -> None:
        answer = self._call_telegram_method(
            "sendMessage",
            {
                "chat_id": self._owner_chat_id,
                "text": job_posting_message_text(job_posting),
                "parse_mode": "HTML",
                "disable_web_page_preview": True,
            },
        )
        if not answer.get("ok"):
            raise JobPostingNotificationError(
                f"Telegram did not deliver {job_posting.unique_key}: {answer.get('description')}"
            )
