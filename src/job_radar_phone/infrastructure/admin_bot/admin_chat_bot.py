"""The chat bot that runs the server from the phone's owner's chat. Interface only: the chat
channel (Telegram or another) is not chosen yet. It answers only its owner's account."""

from typing import Protocol

from job_radar_phone.domain.job_posting import JobPosting


class AdminChatBot(Protocol):
    def notify_about_new_job_posting(self, job_posting: JobPosting) -> None:
        """Also the use case's JobPostingNotifier: one bot both alerts and takes commands."""
        ...

    def listen_for_owner_commands(self) -> None:
        """Blocks and answers the owner's commands: status, logs, pause and resume."""
        ...
