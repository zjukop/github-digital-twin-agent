from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


def _to_bool(value: str | None, default: bool) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _to_int(value: str | None, default: int) -> int:
    if value is None:
        return default
    try:
        return int(value)
    except ValueError:
        return default


def _to_float(value: str | None, default: float) -> float:
    if value is None:
        return default
    try:
        return float(value)
    except ValueError:
        return default


@dataclass(frozen=True)
class Settings:
    github_token: str
    github_email: str | None
    github_owner: str | None
    dry_run: bool
    poll_interval_seconds: int
    search_window_hours: int
    per_page: int
    top_k_candidates: int
    create_repos_per_cycle: int
    max_daily_repos: int
    min_score_to_publish: float
    repo_name_prefix: str
    default_license: str
    default_visibility: str
    runtime_dir: Path
    generated_dir: Path
    db_path: Path
    log_path: Path
    alert_channel: str
    telegram_bot_token: str | None
    telegram_chat_id: str | None
    social_webhook_url: str | None
    openai_api_key: str | None
    openai_base_url: str | None
    openai_model: str
    brain_mode: str
    contribution_enabled: bool
    contribution_query_limit: int
    contribution_actions_per_cycle: int
    contribution_dry_run: bool
    growth_watch_limit: int
    remote_state_enabled: bool
    remote_state_repo: str | None
    remote_state_path: str

    @staticmethod
    def from_env() -> "Settings":
        token = os.environ.get("GITHUB_TOKEN", "").strip()
        if not token:
            raise ValueError("Missing required environment variable: GITHUB_TOKEN")

        runtime_dir = Path(os.environ.get("GDT_RUNTIME_DIR", "runtime")).resolve()
        generated_dir = (runtime_dir / "generated").resolve()
        db_path = Path(os.environ.get("GDT_DB_PATH", runtime_dir / "state.db")).resolve()
        log_path = Path(os.environ.get("GDT_LOG_PATH", runtime_dir / "agent.log")).resolve()

        return Settings(
            github_token=token,
            github_email=os.environ.get("GITHUB_EMAIL"),
            github_owner=os.environ.get("GITHUB_OWNER"),
            dry_run=_to_bool(os.environ.get("GDT_DRY_RUN"), True),
            poll_interval_seconds=_to_int(os.environ.get("GDT_POLL_INTERVAL_SECONDS"), 1800),
            search_window_hours=_to_int(os.environ.get("GDT_SEARCH_WINDOW_HOURS"), 24),
            per_page=_to_int(os.environ.get("GDT_PER_PAGE"), 50),
            top_k_candidates=_to_int(os.environ.get("GDT_TOP_K_CANDIDATES"), 20),
            create_repos_per_cycle=_to_int(os.environ.get("GDT_CREATE_REPOS_PER_CYCLE"), 1),
            max_daily_repos=_to_int(os.environ.get("GDT_MAX_DAILY_REPOS"), 1),
            min_score_to_publish=_to_float(os.environ.get("GDT_MIN_SCORE_TO_PUBLISH"), 0.65),
            repo_name_prefix=os.environ.get("GDT_REPO_NAME_PREFIX", "trend-lab-").strip(),
            default_license=os.environ.get("GDT_DEFAULT_LICENSE", "mit").strip(),
            default_visibility=os.environ.get("GDT_DEFAULT_VISIBILITY", "public").strip(),
            runtime_dir=runtime_dir,
            generated_dir=generated_dir,
            db_path=db_path,
            log_path=log_path,
            alert_channel=os.environ.get("GDT_ALERT_CHANNEL", "none").strip(),
            telegram_bot_token=os.environ.get("GDT_TELEGRAM_BOT_TOKEN"),
            telegram_chat_id=os.environ.get("GDT_TELEGRAM_CHAT_ID"),
            social_webhook_url=os.environ.get("GDT_SOCIAL_WEBHOOK_URL"),
            openai_api_key=os.environ.get("OPENAI_API_KEY"),
            openai_base_url=os.environ.get("OPENAI_BASE_URL"),
            openai_model=os.environ.get("GDT_OPENAI_MODEL", "gpt-5.5"),
            brain_mode=os.environ.get("GDT_BRAIN_MODE", "auto").strip().lower(),
            contribution_enabled=_to_bool(os.environ.get("GDT_CONTRIBUTION_ENABLED"), True),
            contribution_query_limit=_to_int(os.environ.get("GDT_CONTRIBUTION_QUERY_LIMIT"), 20),
            contribution_actions_per_cycle=_to_int(os.environ.get("GDT_CONTRIBUTION_ACTIONS_PER_CYCLE"), 1),
            contribution_dry_run=_to_bool(os.environ.get("GDT_CONTRIBUTION_DRY_RUN"), True),
            growth_watch_limit=_to_int(os.environ.get("GDT_GROWTH_WATCH_LIMIT"), 20),
            remote_state_enabled=_to_bool(os.environ.get("GDT_REMOTE_STATE_ENABLED"), True),
            remote_state_repo=os.environ.get("GDT_REMOTE_STATE_REPO"),
            remote_state_path=os.environ.get("GDT_REMOTE_STATE_PATH", ".digital-twin/state.json"),
        )

    def ensure_directories(self) -> None:
        self.runtime_dir.mkdir(parents=True, exist_ok=True)
        self.generated_dir.mkdir(parents=True, exist_ok=True)
