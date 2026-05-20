from __future__ import annotations

import base64
import json
from datetime import datetime, timezone
from typing import Any

from .config import Settings
from .github_api import GitHubClient
from .models import GrowthSnapshot


class RemoteState:
    def __init__(self, settings: Settings, github: GitHubClient) -> None:
        self.settings = settings
        self.github = github

    def is_enabled(self) -> bool:
        return self.settings.remote_state_enabled and bool(self.settings.remote_state_repo)

    def load(self, owner: str) -> dict[str, Any]:
        if not self.is_enabled():
            return {}
        assert self.settings.remote_state_repo is not None
        blob = self.github.get_file_content(owner, self.settings.remote_state_repo, self.settings.remote_state_path)
        if not blob:
            return {}
        raw = self.github.decode_content_blob(blob)
        if not raw.strip():
            return {}
        try:
            data = json.loads(raw)
            return data if isinstance(data, dict) else {}
        except json.JSONDecodeError:
            return {}

    def save_cycle(
        self,
        owner: str,
        cycle_summary: dict[str, Any],
        snapshots: list[GrowthSnapshot],
    ) -> None:
        if not self.is_enabled():
            return
        assert self.settings.remote_state_repo is not None

        existing_blob = self.github.get_file_content(owner, self.settings.remote_state_repo, self.settings.remote_state_path)
        existing_data: dict[str, Any] = {}
        sha: str | None = None
        if existing_blob:
            sha = str(existing_blob.get("sha", "")) or None
            raw = self.github.decode_content_blob(existing_blob)
            try:
                existing_data = json.loads(raw) if raw else {}
            except json.JSONDecodeError:
                existing_data = {}
            if not isinstance(existing_data, dict):
                existing_data = {}

        history = existing_data.get("cycle_history", [])
        if not isinstance(history, list):
            history = []
        history.append(cycle_summary)
        history = history[-200:]

        growth = existing_data.get("growth_snapshots", [])
        if not isinstance(growth, list):
            growth = []
        growth.extend(
            {
                "repo_name": snap.repo_name,
                "repo_url": snap.repo_url,
                "stars": snap.stars,
                "forks": snap.forks,
                "watchers": snap.watchers,
                "created_at": datetime.now(timezone.utc).isoformat(),
            }
            for snap in snapshots
        )
        growth = growth[-2000:]

        payload = {
            "updated_at": datetime.now(timezone.utc).isoformat(),
            "cycle_history": history,
            "growth_snapshots": growth,
        }
        encoded = base64.b64encode(json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")).decode("utf-8")
        self.github.create_or_update_file(
            owner=owner,
            repo=self.settings.remote_state_repo,
            path=self.settings.remote_state_path,
            content_base64=encoded,
            message="chore: update digital twin remote state",
            sha=sha,
        )
