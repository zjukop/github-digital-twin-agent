from pathlib import Path

from github_digital_twin.config import Settings
from github_digital_twin.pipeline import DigitalTwinPipeline


class _FakeGithub:
    def __init__(self) -> None:
        self.calls = 0

    def get_authenticated_user(self):
        self.calls += 1
        return {"login": "demo-owner"}


def _settings() -> Settings:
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
        runtime_dir=Path("runtime"),
        generated_dir=Path("runtime/generated"),
        db_path=Path("runtime/state.db"),
        log_path=Path("runtime/agent.log"),
        alert_channel="none",
        telegram_bot_token=None,
        telegram_chat_id=None,
        social_webhook_url=None,
        openai_api_key=None,
        openai_base_url=None,
        openai_model="gpt-5.5",
        brain_mode="rules",
        contribution_enabled=False,
        contribution_query_limit=20,
        contribution_actions_per_cycle=1,
        contribution_dry_run=True,
        growth_watch_limit=20,
        remote_state_enabled=False,
        remote_state_repo=None,
        remote_state_path=".digital-twin/state.json",
    )


def test_resolve_owner_uses_cache() -> None:
    pipeline = DigitalTwinPipeline(_settings())
    fake = _FakeGithub()
    pipeline.github = fake  # type: ignore[assignment]
    first = pipeline._resolve_owner()
    second = pipeline._resolve_owner()
    assert first == "demo-owner"
    assert second == "demo-owner"
    assert fake.calls == 1
