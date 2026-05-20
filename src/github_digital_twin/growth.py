from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime, timezone

from .brain import AIBrain
from .config import Settings
from .github_api import GitHubClient
from .models import ContributionTarget, GrowthSnapshot, RepoIdea, TrendRepo
from .storage import StateStore


logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class ContributionAction:
    target: ContributionTarget
    comment_body: str


class GrowthManager:
    def __init__(
        self,
        settings: Settings,
        github: GitHubClient,
        store: StateStore,
        ai_brain: AIBrain | None,
    ) -> None:
        self.settings = settings
        self.github = github
        self.store = store
        self.ai_brain = ai_brain

    def run_contribution_loop(self, trend_repos: list[TrendRepo], actor_login: str | None = None) -> int:
        if not self.settings.contribution_enabled:
            return 0
        try:
            targets = self._discover_contribution_targets(trend_repos)
        except Exception as exc:  # noqa: BLE001
            logger.warning("contribution_discovery_failed err=%s", exc)
            return 0
        if not targets:
            return 0
        executed = 0
        for target in targets[: max(1, self.settings.contribution_actions_per_cycle)]:
            if self.store.has_recent_contribution(target.repo_full_name, target.issue_number):
                continue
            if actor_login and self._already_commented_by_actor(target, actor_login):
                self.store.record_contribution(target.repo_full_name, target.issue_number, "already_commented")
                continue
            try:
                action = self._build_contribution_action(target)
            except Exception as exc:  # noqa: BLE001
                logger.warning("contribution_action_build_failed repo=%s issue=%s err=%s", target.repo_full_name, target.issue_number, exc)
                continue
            if self.settings.contribution_dry_run:
                logger.info(
                    "contribution_dry_run repo=%s issue=%s",
                    target.repo_full_name,
                    target.issue_number,
                )
                self.store.record_contribution(target.repo_full_name, target.issue_number, "dry_run")
                executed += 1
                continue
            try:
                self.github.create_issue_comment(
                    repo_full_name=target.repo_full_name,
                    issue_number=target.issue_number,
                    body=action.comment_body,
                )
            except Exception as exc:  # noqa: BLE001
                logger.warning("contribution_comment_failed repo=%s issue=%s err=%s", target.repo_full_name, target.issue_number, exc)
                continue
            self.store.record_contribution(target.repo_full_name, target.issue_number, "commented")
            executed += 1
        return executed

    def capture_growth_metrics(self, owner: str) -> list[GrowthSnapshot]:
        try:
            repos = self.github.list_owned_repos(owner=owner, visibility=self.settings.default_visibility.lower())
        except Exception as exc:  # noqa: BLE001
            logger.warning("growth_metrics_list_failed err=%s", exc)
            return []
        sorted_repos = sorted(
            repos,
            key=lambda r: int(r.get("stargazers_count", 0)),
            reverse=True,
        )[: max(1, self.settings.growth_watch_limit)]
        snapshots: list[GrowthSnapshot] = []
        for repo in sorted_repos:
            name = str(repo.get("name", ""))
            url = str(repo.get("html_url", ""))
            snap = GrowthSnapshot(
                repo_name=name,
                repo_url=url,
                stars=int(repo.get("stargazers_count", 0)),
                forks=int(repo.get("forks_count", 0)),
                watchers=int(repo.get("subscribers_count", 0) or repo.get("watchers_count", 0)),
            )
            self.store.record_growth_snapshot(snap)
            snapshots.append(snap)
        return snapshots

    def _discover_contribution_targets(self, trend_repos: list[TrendRepo]) -> list[ContributionTarget]:
        since = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        candidates: list[ContributionTarget] = []
        for repo in trend_repos[:5]:
            query = (
                f"repo:{repo.full_name} is:issue is:open "
                "(label:\"good first issue\" OR label:\"help wanted\") "
                f"updated:>={since}"
            )
            issues = self.github.search_recent_issues(query=query, per_page=self.settings.contribution_query_limit)
            for issue in issues[:3]:
                issue_number = int(issue.get("number", 0))
                if issue_number <= 0:
                    continue
                candidates.append(
                    ContributionTarget(
                        repo_full_name=repo.full_name,
                        issue_number=issue_number,
                        issue_title=str(issue.get("title", "")),
                        issue_url=str(issue.get("html_url", "")),
                        rationale="matches good-first-issue/help-wanted and recent activity",
                    )
                )
        return candidates

    def _build_contribution_action(self, target: ContributionTarget) -> ContributionAction:
        if self.ai_brain:
            try:
                body = self._llm_comment(target)
                return ContributionAction(target=target, comment_body=body)
            except Exception as exc:  # noqa: BLE001
                logger.warning("contribution_llm_fallback err=%s", exc)
                if self.settings.brain_mode == "llm":
                    raise
        fallback = (
            "Hi maintainers, I can help on this issue.\n\n"
            "I reviewed the context and can submit an implementation with tests. "
            "If no one is assigned, I can take it and open a PR soon."
        )
        return ContributionAction(target=target, comment_body=fallback)

    def _llm_comment(self, target: ContributionTarget) -> str:
        assert self.ai_brain is not None
        prompt = (
            "Write a concise, high-signal GitHub issue comment to claim and scope work.\n"
            "Tone: collaborative, concrete, technical.\n"
            "No markdown title.\n\n"
            f"Repo: {target.repo_full_name}\n"
            f"Issue #{target.issue_number}: {target.issue_title}\n"
            f"Reason: {target.rationale}\n"
            f"URL: {target.issue_url}"
        )
        response = self.ai_brain.client.responses.create(
            model=self.ai_brain.model,
            input=prompt,
            instructions="Output plain text only.",
            store=False,
            reasoning={"effort": "low"},
        )
        text = response.output_text.strip()
        if not text:
            raise ValueError("empty llm comment")
        return text

    def _already_commented_by_actor(self, target: ContributionTarget, actor_login: str) -> bool:
        comments = self.github.list_issue_comments(
            repo_full_name=target.repo_full_name,
            issue_number=target.issue_number,
            per_page=100,
        )
        actor = actor_login.strip().lower()
        for comment in comments:
            login = str(comment.get("user", {}).get("login", "")).strip().lower()
            if login == actor:
                return True
        return False
