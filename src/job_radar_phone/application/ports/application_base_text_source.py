"""The owner's base application text, which the agent only adjusts for each posting."""

from typing import Protocol


class ApplicationBaseTextSource(Protocol):
    def read_application_base_text(self) -> str | None:
        """None when the owner has not set it up yet."""
        ...
