from pathlib import Path

from github_digital_twin.config import Settings
from github_digital_twin.models import GrowthSnapshot
from github_digital_twin.remote_state import RemoteState


class _FakeGithub:
    def __init__(self) -> None:
        self.saved = None
        self.sha = "abc123"
        self.existing = None

    def get_file_content(self, owner: str, repo: str, path: str, branch=None):  # noqa: ARG002
        return self.existing

    def decode_content_blob(self, content_blob):  # noqa: ARG002
        return ""

    def create_or_update_file(self, owner, repo, path, content_base64, message, branch=None, sha=None):  # noqa: ARG002
        self.saved = {"owner": owner, "repo": repo, "path": path, "message": message, "sha": sha, "content": content_base64}
        return {"content": {"sha": "next"}}


def _settings(tmp_path: Path) -> Settings:
    return Settings(
        github_token="x",
        github_email=None,
        github_owner=None,
        dry_run=True,
        poll_interval_seconds=1800,
        search_window_hours=24,
        per_page=50,
        top_k_candidates=20,
        create_repos_per_cycle=1,
        max_daily_repos=1,
        min_score_to_publish=0.65,
        repo_name_prefix="trend-lab",
        default_license="mit",
        default_visibility="public",
        runtime_dir=tmp_path,
        generated_dir=tmp_path / "generated",
        db_path=tmp_path / "state.db",
        log_path=tmp_path / "agent.log",
        alert_channel="none",
        telegram_bot_token=None,
        telegram_chat_id=None,
        social_webhook_url=None,
        openai_api_key=None,
        openai_base_url=None,
        openai_model="gpt-5.5",
        brain_mode="rules",
        contribution_enabled=True,
        contribution_query_limit=20,
        contribution_actions_per_cycle=1,
        contribution_dry_run=True,
        growth_watch_limit=20,
        remote_state_enabled=True,
        remote_state_repo="my-ops-repo",
        remote_state_path=".digital-twin/state.json",
    )


def test_remote_state_save_cycle(tmp_path: Path) -> None:
    settings = _settings(tmp_path)
    fake = _FakeGithub()
    state = RemoteState(settings, fake)  # type: ignore[arg-type]
    state.save_cycle(
        owner="demo",
        cycle_summary={"published": 1, "failures": 0},
        snapshots=[GrowthSnapshot(repo_name="r1", repo_url="u", stars=1, forks=0, watchers=0)],
    )
    assert fake.saved is not None
    assert fake.saved["repo"] == "my-ops-repo"
