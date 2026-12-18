"""SeenJobPostingRepository on SQLite, which Python ships with: the history survives restarts."""

import sqlite3
from pathlib import Path

from job_radar_phone.domain.job_posting import JobPosting

_CREATE_SEEN_JOB_POSTINGS_TABLE = """
CREATE TABLE IF NOT EXISTS seen_job_postings (
    unique_key TEXT PRIMARY KEY,
    source_site_name TEXT NOT NULL,
    title TEXT NOT NULL,
    company_name TEXT NOT NULL,
    url TEXT NOT NULL,
    first_seen_at TEXT NOT NULL DEFAULT (datetime('now'))
)
"""


class SqliteSeenJobPostingRepository:
    def __init__(self, database_location: Path | str) -> None:
        """database_location is a file path, or ":memory:" for tests."""
        self._connection = sqlite3.connect(database_location)
        self._connection.execute(_CREATE_SEEN_JOB_POSTINGS_TABLE)

    def was_already_seen(self, job_posting: JobPosting) -> bool:
        matching_row = self._connection.execute(
            "SELECT 1 FROM seen_job_postings WHERE unique_key = ?", (job_posting.unique_key,)
        ).fetchone()
        return matching_row is not None

    def remember_as_seen(self, job_posting: JobPosting) -> None:
        with self._connection:
            self._connection.execute(
                "INSERT OR IGNORE INTO seen_job_postings"
                " (unique_key, source_site_name, title, company_name, url) VALUES (?, ?, ?, ?, ?)",
                (
                    job_posting.unique_key,
                    job_posting.source_site_name,
                    job_posting.title,
                    job_posting.company_name,
                    job_posting.url,
                ),
            )

    def close(self) -> None:
        self._connection.close()
