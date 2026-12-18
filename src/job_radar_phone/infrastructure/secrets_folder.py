"""Where the phone keeps its secrets, outside the repository: tokens, the agent API key and
the base application text, each in its own file with mode 600."""

from pathlib import Path

SECRETS_FOLDER = Path.home() / ".config" / "job-radar-phone"
