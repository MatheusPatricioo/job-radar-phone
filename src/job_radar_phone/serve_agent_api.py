"""Serves the agent API on 127.0.0.1 until stopped. Run by the termux-services service.

    python -m job_radar_phone.serve_agent_api --history PATH [--port 8780]

The API key is read from ~/.config/job-radar-phone/agent_api_key (mode 600), never printed."""

import argparse
from pathlib import Path

from job_radar_phone.application.review_collected_job_postings import ReviewCollectedJobPostings
from job_radar_phone.infrastructure.agent_http_api import build_agent_http_server
from job_radar_phone.infrastructure.application_base_text_file import ApplicationBaseTextFile
from job_radar_phone.infrastructure.sqlite_job_posting_repository import (
    SqliteJobPostingRepository,
)
from job_radar_phone.infrastructure.telegram_job_posting_notifier import DEFAULT_SECRETS_FOLDER

AGENT_API_KEY_FILE = DEFAULT_SECRETS_FOLDER / "agent_api_key"
DEFAULT_AGENT_API_PORT = 8780


def main() -> None:
    argument_parser = argparse.ArgumentParser(description=__doc__)
    argument_parser.add_argument("--history", required=True, help="SQLite file of postings")
    argument_parser.add_argument("--port", type=int, default=DEFAULT_AGENT_API_PORT)
    arguments = argument_parser.parse_args()

    agent_api_key = AGENT_API_KEY_FILE.read_text(encoding="utf-8").strip()
    job_posting_repository = SqliteJobPostingRepository(Path(arguments.history))
    agent_http_server = build_agent_http_server(
        ReviewCollectedJobPostings(job_posting_repository, ApplicationBaseTextFile()),
        agent_api_key,
        arguments.port,
    )
    print(f"Agent API listening on 127.0.0.1:{arguments.port}", flush=True)
    try:
        agent_http_server.serve_forever()
    finally:
        agent_http_server.server_close()
        job_posting_repository.close()


if __name__ == "__main__":
    main()
