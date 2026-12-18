"""The job posting history on SQLite, which Python ships with: it survives restarts. It
remembers which postings were seen (for the collector) and what the AI agent decided about
each one (for the agent API)."""

import sqlite3
from datetime import UTC, datetime
from pathlib import Path

from job_radar_phone.domain.collected_job_posting import (
    AgentDecision,
    ApplicationStatus,
    CollectedJobPosting,
)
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

_COLUMNS_ADDED_FOR_THE_AGENT_API = {
    "location": "TEXT NOT NULL DEFAULT ''",
    "description": "TEXT NOT NULL DEFAULT ''",
    "published_at": "TEXT",
    "application_status": f"TEXT NOT NULL DEFAULT '{ApplicationStatus.PENDING}'",
    "agent_note": "TEXT NOT NULL DEFAULT ''",
    "status_updated_at": "TEXT",
}
"""Added to databases made before the agent API; existing rows get the defaults."""

_SELECT_COLLECTED_JOB_POSTINGS = (
    "SELECT unique_key, source_site_name, title, company_name, location, url, description,"
    " published_at, first_seen_at, application_status, agent_note, status_updated_at"
    " FROM seen_job_postings"
)

_SQLITE_TIMESTAMP_FORMAT = "%Y-%m-%d %H:%M:%S"
"""The format of datetime('now'), always UTC; it sorts as text."""


def _as_sqlite_timestamp(moment: datetime) -> str:
    """A moment without a time zone is taken as UTC."""
    moment_in_utc = moment.astimezone(UTC) if moment.tzinfo else moment
    return moment_in_utc.strftime(_SQLITE_TIMESTAMP_FORMAT)


def _from_sqlite_timestamp(stored_text: str) -> datetime:
    return datetime.strptime(stored_text, _SQLITE_TIMESTAMP_FORMAT).replace(tzinfo=UTC)


def _collected_job_posting_from_row(row: sqlite3.Row) -> CollectedJobPosting:
    return CollectedJobPosting(
        unique_key=row["unique_key"],
        source_site_name=row["source_site_name"],
        title=row["title"],
        company_name=row["company_name"],
        location=row["location"],
        url=row["url"],
        description=row["description"],
        published_at=datetime.fromisoformat(row["published_at"]) if row["published_at"] else None,
        first_seen_at=_from_sqlite_timestamp(row["first_seen_at"]),
        application_status=ApplicationStatus(row["application_status"]),
        agent_note=row["agent_note"],
        status_updated_at=(
            _from_sqlite_timestamp(row["status_updated_at"]) if row["status_updated_at"] else None
        ),
    )


class SqliteJobPostingRepository:
    def __init__(self, database_location: Path | str) -> None:
        """database_location is a file path, or ":memory:" for tests. The connection may be
        used from another thread (the HTTP server's), but by one thread at a time."""
        self._connection = sqlite3.connect(database_location, timeout=30, check_same_thread=False)
        self._connection.row_factory = sqlite3.Row
        with self._connection:
            self._connection.execute(_CREATE_SEEN_JOB_POSTINGS_TABLE)
            self._add_missing_columns()

    def _add_missing_columns(self) -> None:
        existing_column_names = {
            column_row["name"]
            for column_row in self._connection.execute("PRAGMA table_info(seen_job_postings)")
        }
        for column_name, column_definition in _COLUMNS_ADDED_FOR_THE_AGENT_API.items():
            if column_name not in existing_column_names:
                self._connection.execute(
                    f"ALTER TABLE seen_job_postings ADD COLUMN {column_name} {column_definition}"
                )

    def was_already_seen(self, job_posting: JobPosting) -> bool:
        matching_row = self._connection.execute(
            "SELECT 1 FROM seen_job_postings WHERE unique_key = ?", (job_posting.unique_key,)
        ).fetchone()
        return matching_row is not None

    def remember_as_seen(self, job_posting: JobPosting) -> None:
        with self._connection:
            self._connection.execute(
                "INSERT OR IGNORE INTO seen_job_postings (unique_key, source_site_name, title,"
                " company_name, url, location, description, published_at)"
                " VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    job_posting.unique_key,
                    job_posting.source_site_name,
                    job_posting.title,
                    job_posting.company_name,
                    job_posting.url,
                    job_posting.location,
                    job_posting.description,
                    job_posting.published_at.isoformat() if job_posting.published_at else None,
                ),
            )

    def list_collected_job_postings(
        self, application_status: ApplicationStatus | None, collected_since: datetime | None
    ) -> list[CollectedJobPosting]:
        conditions = ["1 = 1"]
        parameters: list[str] = []
        if application_status is not None:
            conditions.append("application_status = ?")
            parameters.append(application_status)
        if collected_since is not None:
            conditions.append("first_seen_at >= ?")
            parameters.append(_as_sqlite_timestamp(collected_since))
        # shortcut: no paging; fine for a few hundred postings, add LIMIT/OFFSET past that.
        rows = self._connection.execute(
            f"{_SELECT_COLLECTED_JOB_POSTINGS} WHERE {' AND '.join(conditions)}"
            " ORDER BY first_seen_at, unique_key",
            parameters,
        ).fetchall()
        return [_collected_job_posting_from_row(row) for row in rows]

    def find_collected_job_posting(self, unique_key: str) -> CollectedJobPosting | None:
        row = self._connection.execute(
            f"{_SELECT_COLLECTED_JOB_POSTINGS} WHERE unique_key = ?", (unique_key,)
        ).fetchone()
        return _collected_job_posting_from_row(row) if row else None

    def record_agent_decision(
        self, unique_key: str, agent_decision: AgentDecision, decided_at: datetime
    ) -> bool:
        with self._connection:
            cursor = self._connection.execute(
                "UPDATE seen_job_postings"
                " SET application_status = ?, agent_note = ?, status_updated_at = ?"
                " WHERE unique_key = ? AND application_status != ?",
                (
                    agent_decision.application_status,
                    agent_decision.note,
                    _as_sqlite_timestamp(decided_at),
                    unique_key,
                    ApplicationStatus.APPLIED,
                ),
            )
        return cursor.rowcount == 1

    def close(self) -> None:
        self._connection.close()
