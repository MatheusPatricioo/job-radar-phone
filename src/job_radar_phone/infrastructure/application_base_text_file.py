"""The base application text in a private file outside the repository, written by the
owner: ~/.config/job-radar-phone/application_base_text.md (mode 600)."""

from pathlib import Path

from job_radar_phone.infrastructure.telegram_job_posting_notifier import DEFAULT_SECRETS_FOLDER

DEFAULT_APPLICATION_BASE_TEXT_FILE = DEFAULT_SECRETS_FOLDER / "application_base_text.md"
UNFILLED_SECTION_MARKER = "VAZIA: escreva aqui"
"""Left in each empty section of the template: while one remains, the text is not ready."""


class ApplicationBaseTextFile:
    def __init__(self, file_path: Path = DEFAULT_APPLICATION_BASE_TEXT_FILE) -> None:
        self._file_path = file_path

    def read_application_base_text(self) -> str | None:
        """Read on every call, so edits to the file count without a restart. None while the
        file is missing or still has an unfilled section, so nothing half-written is sent."""
        try:
            application_base_text = self._file_path.read_text(encoding="utf-8")
        except FileNotFoundError:
            return None
        if UNFILLED_SECTION_MARKER in application_base_text:
            return None
        return application_base_text
