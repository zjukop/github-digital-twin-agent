from __future__ import annotations

import os
import sys
from pathlib import Path

from github_digital_twin.health import evaluate_health
from github_digital_twin.storage import StateStore


def main() -> int:
    db_path = Path(os.environ.get("GDT_DB_PATH", "runtime/state.db")).resolve()
    store = StateStore(db_path)
    status = evaluate_health(store)
    print(status.message)
    return 0 if status.ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
