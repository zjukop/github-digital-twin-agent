from __future__ import annotations

import logging
from datetime import datetime, timezone

from .brain import AIBrain
from .config import Settings
from .content import write_generated_repo, write_generated_repo_files
from .growth import GrowthManager
from .github_api import GitHubClient
from .models import RepoIdea, TrendRepo
from .publisher import Publisher
from .remote_state import RemoteState
from .scoring import generate_ideas
from .social import SocialPublisher, build_x_draft
from .storage import DailyQuota, StateStore


logger = logging.getLogger(__name__)


def _sanitize_repo_name(raw: str) -> str:
    allowed = []
    for ch in raw.lower():
        if ch.isalnum() or ch in {"-", "_"}:
            allowed.append(ch)
        elif ch in {" ", "."}:
            allowed.append("-")
    cleaned = "".join(allowed).strip("-_")
    while "--" in cleaned:
        cleaned = cleaned.replace("--", "-")
    return cleaned[:90] or "trend-project"


def _make_repo_name(settings: Settings, base_slug: str, existing: set[str]) -> str:
    prefix = _sanitize_repo_name(settings.repo_name_prefix).strip("-")
    base = _sanitize_repo_name(base_slug)
    date_suffix = datetime.now(timezone.utc).strftime("%y%m%d")
    candidate = f"{prefix}-{base}-{date_suffix}" if prefix else f"{base}-{date_suffix}"
    if candidate not in existing:
        return candidate
    for i in range(2, 30):
        alternate = f"{candidate}-{i}"
        if alternate not in existing:
            return alternate
    return f"{candidate}-{int(datetime.now(timezone.utc).timestamp())}"


class DigitalTwinPipeline:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.settings.ensure_directories()
        self.store = StateStore(settings.db_path)
        self.github = GitHubClient(settings.github_token)
        self.publisher = Publisher(settings, self.github)
        self.social = SocialPublisher(settings.social_webhook_url)
        self.ai_brain = (
            AIBrain(settings.openai_api_key, settings.openai_model, settings.openai_base_url)
            if settings.openai_api_key and settings.brain_mode in {"auto", "llm"}
            else None
        )
        self._owner_cache: str | None = None
        if settings.brain_mode == "llm" and not settings.openai_api_key:
            raise ValueError("GDT_BRAIN_MODE=llm requires OPENAI_API_KEY")
        self.growth = GrowthManager(settings, self.github, self.store, self.ai_brain)
        self.remote_state = RemoteState(settings, self.github)

    def run_cycle(self) -> None:
        try:
            owner = self._resolve_owner()
            prefix = _sanitize_repo_name(self.settings.repo_name_prefix).strip("-")
            visibility = self.settings.default_visibility.lower()
            quota_count = self.github.count_repos_created_today(
                owner=owner,
                name_prefix=prefix,
                visibility=visibility,
            )
            local_quota = self.store.published_count_today()
            quota = DailyQuota(
                date_key=local_quota.date_key,
                published_count=max(local_quota.published_count, quota_count),
            )
            if quota.published_count >= self.settings.max_daily_repos:
                message = f"Daily quota reached: {quota.published_count}/{self.settings.max_daily_repos}"
                logger.info(message)
                self.store.log_cycle("skipped", message)
                return

            repos = self.github.search_trending_repos(
                since_hours=self.settings.search_window_hours,
                per_page=self.settings.per_page,
            )
            if not repos:
                self.store.log_cycle("empty", "No trend repositories discovered")
                return

            ideas = self._generate_ideas(repos[: self.settings.top_k_candidates])
            if not ideas:
                self.store.log_cycle("empty", "No idea generated")
                return
            remote_existing = self.github.list_repo_names(owner=owner, visibility=visibility)
            existing = {name.lower() for name in self.store.recently_used_names()}
            existing.update(remote_existing)
            published = 0
            failures: list[str] = []

            for idea in ideas:
                if idea.score < self.settings.min_score_to_publish:
                    continue
                if quota.published_count + published >= self.settings.max_daily_repos:
                    break
                repo_name = _make_repo_name(self.settings, idea.slug, existing)
                existing.add(repo_name)
                local_repo_dir = self._write_repo(repo_name, idea)
                result = self.publisher.publish_repository(repo_name, local_repo_dir, idea.pitch)

                if result.created or result.reason == "dry_run":
                    self.store.record_published_repo(repo_name=repo_name, niche=idea.niche, score=idea.score)
                    published += 1
                    logger.info("%s: %s score=%s url=%s", result.reason, repo_name, idea.score, result.repo_url)
                    draft = build_x_draft(repo_name, result.repo_url, idea)
                    try:
                        social_sent = self.social.publish(draft)
                        if social_sent:
                            logger.info("social_posted: repo=%s", repo_name)
                    except Exception as exc:  # noqa: BLE001
                        logger.warning("social_publish_failed repo=%s err=%s", repo_name, exc)
                else:
                    failures.append(f"{repo_name}:{result.reason}")

            contribution_count = self.growth.run_contribution_loop(repos, actor_login=owner)
            snapshots = self.growth.capture_growth_metrics(owner)
            logger.info(
                "cycle_summary published=%s failures=%s contributions=%s snapshots=%s",
                published,
                len(failures),
                contribution_count,
                len(snapshots),
            )
            try:
                cycle_summary = {
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                    "published": published,
                    "failures": len(failures),
                    "contributions": contribution_count,
                    "snapshots": len(snapshots),
                }
                self.remote_state.save_cycle(owner=owner, cycle_summary=cycle_summary, snapshots=snapshots)
            except Exception as exc:  # noqa: BLE001
                logger.warning("remote_state_save_failed err=%s", exc)

            if published > 0:
                self.store.log_cycle(
                    "ok",
                    f"published={published} failures={len(failures)} contributions={contribution_count} snapshots={len(snapshots)}",
                )
            elif failures:
                self.store.log_cycle("failed", ";".join(failures))
            else:
                self.store.log_cycle(
                    "skipped",
                    f"No candidate exceeded score threshold; contributions={contribution_count} snapshots={len(snapshots)}",
                )
        except Exception as exc:  # noqa: BLE001
            self.store.log_cycle("failed", f"exception:{type(exc).__name__}:{exc}")
            raise

    def _generate_ideas(self, repos: list[TrendRepo]) -> list[RepoIdea]:
        limit = max(1, self.settings.create_repos_per_cycle)
        if self.ai_brain:
            try:
                result = self.ai_brain.generate_ideas(repos, limit=limit)
                if result.ideas:
                    logger.info("brain=llm model=%s ideas=%s", result.used_model, len(result.ideas))
                    return result.ideas
            except Exception as exc:  # noqa: BLE001
                logger.warning("llm_brain_failed fallback=rules err=%s", exc)
                if self.settings.brain_mode == "llm":
                    raise
        return generate_ideas(repos, limit=limit)

    def _write_repo(self, repo_name: str, idea: RepoIdea):
        if self.ai_brain:
            try:
                files = self.ai_brain.generate_repo_files(idea)
                required = {"README.md", "pyproject.toml", "tests/test_smoke.py"}
                if required.issubset(set(files.keys())) and any(path.endswith("/main.py") for path in files):
                    logger.info("repo_content=llm repo=%s files=%s", repo_name, len(files))
                    return write_generated_repo_files(self.settings.generated_dir, repo_name, files)
                logger.warning("llm_repo_files_incomplete fallback=template repo=%s", repo_name)
            except Exception as exc:  # noqa: BLE001
                logger.warning("llm_repo_files_failed fallback=template repo=%s err=%s", repo_name, exc)
                if self.settings.brain_mode == "llm":
                    raise
        return write_generated_repo(self.settings.generated_dir, repo_name, idea)

    def _resolve_owner(self) -> str:
        if self._owner_cache:
            return self._owner_cache
        if self.settings.github_owner:
            self._owner_cache = self.settings.github_owner
            return self._owner_cache
        user = self.github.get_authenticated_user()
        owner = str(user.get("login", "")).strip()
        if not owner:
            raise ValueError("Unable to resolve github owner from token")
        self._owner_cache = owner
        return owner
