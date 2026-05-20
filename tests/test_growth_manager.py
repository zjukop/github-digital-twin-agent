from pathlib import Path
from types import SimpleNamespace

from github_digital_twin.config import Settings
from github_digital_twin.growth import GrowthManager
from github_digital_twin.models import TrendRepo
from github_digital_twin.storage import StateStore


class _FakeGithub:
    def __init__(self, comments=None):
        self._comments = comments if comments is not None else []
        self.commented = 0

    def list_issue_comments(self, repo_full_name: str, issue_number: int, per_page: int = 100):  # noqa: ARG002
        return self._comments

    def create_issue_comment(self, repo_full_name: str, issue_number: int, body: str):  # noqa: ARG002
        self.commented += 1
        return {"id": 1}

    def list_owned_repos(self, owner: str, visibility: str = "all"):  # noqa: ARG002
        return []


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
        contribution_dry_run=False,
        growth_watch_limit=20,
        remote_state_enabled=False,
        remote_state_repo=None,
        remote_state_path=".digital-twin/state.json",
    )


def _trend_repo() -> TrendRepo:
    from datetime import datetime, timezone

    now = datetime.now(timezone.utc)
    return TrendRepo(
        full_name="a/b",
        name="b",
        owner="a",
        description="demo",
        html_url="https://github.com/a/b",
        stargazers_count=10,
        forks_count=1,
        open_issues_count=3,
        language="python",
        topics=["ai"],
        created_at=now,
        updated_at=now,
    )


def test_skip_contribution_when_already_commented(tmp_path: Path) -> None:
    settings = _settings(tmp_path)
    store = StateStore(settings.db_path)
    fake = _FakeGithub(comments=[{"user": {"login": "demo-user"}}])
    manager = GrowthManager(settings, fake, store, ai_brain=None)  # type: ignore[arg-type]

    manager._discover_contribution_targets = lambda trend_repos: [  # type: ignore[method-assign]
        SimpleNamespace(repo_full_name="a/b", issue_number=1, issue_title="x", issue_url="u", rationale="r")
    ]
    manager._build_contribution_action = (  # type: ignore[method-assign]
        lambda target: SimpleNamespace(target=target, comment_body="ok")
    )

    executed = manager.run_contribution_loop([_trend_repo()], actor_login="demo-user")
    assert executed == 0
    assert fake.commented == 0


def test_contribution_discovery_failure_is_non_blocking(tmp_path: Path) -> None:
    settings = _settings(tmp_path)
    store = StateStore(settings.db_path)
    fake = _FakeGithub()
    manager = GrowthManager(settings, fake, store, ai_brain=None)  # type: ignore[arg-type]
    manager._discover_contribution_targets = lambda trend_repos: (_ for _ in ()).throw(RuntimeError("boom"))  # type: ignore[method-assign]
    executed = manager.run_contribution_loop([_trend_repo()], actor_login="demo-user")
    assert executed == 0
