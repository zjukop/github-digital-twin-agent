from datetime import datetime, timezone
from pathlib import Path

from github_digital_twin.models import GrowthSnapshot
from github_digital_twin.storage import StateStore


def test_contribution_record_and_dedupe(tmp_path: Path) -> None:
    db = tmp_path / "state.db"
    store = StateStore(db)
    assert not store.has_recent_contribution("a/b", 1)
    store.record_contribution("a/b", 1, "dry_run")
    assert store.has_recent_contribution("a/b", 1)


def test_contribution_dedupe_respects_hours(tmp_path: Path) -> None:
    db = tmp_path / "state.db"
    store = StateStore(db)
    store.record_contribution("a/b", 2, "dry_run")
    assert store.has_recent_contribution("a/b", 2, hours=72)

    old_time = datetime(2000, 1, 1, 0, 0, 0, tzinfo=timezone.utc).isoformat()
    with store._connect() as conn:  # pylint: disable=protected-access
        conn.execute("UPDATE contributions SET created_at = ? WHERE issue_number = 2", (old_time,))
        conn.commit()
    assert not store.has_recent_contribution("a/b", 2, hours=72)


def test_growth_snapshot_record(tmp_path: Path) -> None:
    db = tmp_path / "state.db"
    store = StateStore(db)
    snap = GrowthSnapshot(
        repo_name="demo",
        repo_url="https://github.com/me/demo",
        stars=10,
        forks=2,
        watchers=1,
    )
    store.record_growth_snapshot(snap)
    with store._connect() as conn:  # pylint: disable=protected-access
        row = conn.execute("SELECT COUNT(*) FROM growth_snapshots").fetchone()
    assert int(row[0] if row else 0) == 1
