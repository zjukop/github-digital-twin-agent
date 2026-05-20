from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

from .models import GrowthSnapshot


@dataclass(frozen=True)
class DailyQuota:
    date_key: str
    published_count: int


@dataclass(frozen=True)
class CycleLog:
    started_at: str
    status: str
    message: str


class StateStore:
    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self.db_path)

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS published_repos (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    repo_name TEXT NOT NULL,
                    niche TEXT NOT NULL,
                    score REAL NOT NULL,
                    created_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS cycle_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    started_at TEXT NOT NULL,
                    status TEXT NOT NULL,
                    message TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS contributions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    repo_full_name TEXT NOT NULL,
                    issue_number INTEGER NOT NULL,
                    action TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS growth_snapshots (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    repo_name TEXT NOT NULL,
                    repo_url TEXT NOT NULL,
                    stars INTEGER NOT NULL,
                    forks INTEGER NOT NULL,
                    watchers INTEGER NOT NULL,
                    created_at TEXT NOT NULL
                )
                """
            )
            conn.commit()

    def log_cycle(self, status: str, message: str) -> None:
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO cycle_logs (started_at, status, message) VALUES (?, ?, ?)",
                (datetime.now(timezone.utc).isoformat(), status, message),
            )
            conn.commit()

    def record_published_repo(self, repo_name: str, niche: str, score: float) -> None:
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO published_repos (repo_name, niche, score, created_at) VALUES (?, ?, ?, ?)",
                (repo_name, niche, score, datetime.now(timezone.utc).isoformat()),
            )
            conn.commit()

    def published_count_today(self) -> DailyQuota:
        date_key = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        with self._connect() as conn:
            row = conn.execute(
                "SELECT COUNT(*) FROM published_repos WHERE substr(created_at, 1, 10) = ?",
                (date_key,),
            ).fetchone()
        return DailyQuota(date_key=date_key, published_count=int(row[0] if row else 0))

    def recently_used_names(self, limit: int = 100) -> set[str]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT repo_name FROM published_repos ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return {str(r[0]) for r in rows}

    def get_last_cycle(self) -> CycleLog | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT started_at, status, message FROM cycle_logs ORDER BY id DESC LIMIT 1"
            ).fetchone()
        if not row:
            return None
        return CycleLog(started_at=str(row[0]), status=str(row[1]), message=str(row[2]))

    def has_recent_contribution(self, repo_full_name: str, issue_number: int, hours: int = 72) -> bool:
        threshold = (datetime.now(timezone.utc) - timedelta(hours=max(1, hours))).isoformat()
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT COUNT(*)
                FROM contributions
                WHERE repo_full_name = ?
                  AND issue_number = ?
                  AND created_at >= ?
                """,
                (repo_full_name, issue_number, threshold),
            ).fetchone()
        return int(row[0] if row else 0) > 0

    def record_contribution(self, repo_full_name: str, issue_number: int, action: str) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO contributions (repo_full_name, issue_number, action, created_at)
                VALUES (?, ?, ?, ?)
                """,
                (repo_full_name, issue_number, action, datetime.now(timezone.utc).isoformat()),
            )
            conn.commit()

    def record_growth_snapshot(self, snapshot: GrowthSnapshot) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO growth_snapshots (repo_name, repo_url, stars, forks, watchers, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    snapshot.repo_name,
                    snapshot.repo_url,
                    snapshot.stars,
                    snapshot.forks,
                    snapshot.watchers,
                    datetime.now(timezone.utc).isoformat(),
                ),
            )
            conn.commit()
