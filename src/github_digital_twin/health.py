from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone

from .storage import StateStore


@dataclass(frozen=True)
class HealthStatus:
    ok: bool
    message: str


def evaluate_health(store: StateStore, max_stale_minutes: int = 120) -> HealthStatus:
    now = datetime.now(timezone.utc)
    row = store.get_last_cycle()
    if not row:
        return HealthStatus(ok=False, message="no cycle logs yet")
    started_at = datetime.fromisoformat(row.started_at)
    status = row.status
    message = row.message
    age_min = (now - started_at).total_seconds() / 60
    if age_min > max_stale_minutes:
        return HealthStatus(ok=False, message=f"stale heartbeat age={age_min:.1f}m status={status}")
    if status == "failed":
        return HealthStatus(ok=False, message=f"last cycle failed: {message}")
    return HealthStatus(ok=True, message=f"healthy status={status} age={age_min:.1f}m")
