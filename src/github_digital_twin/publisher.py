from __future__ import annotations

from pathlib import Path

from .config import Settings
from .content import encode_file_base64
from .github_api import GitHubClient
from .models import PublishResult


class Publisher:
    def __init__(self, settings: Settings, github: GitHubClient) -> None:
        self.settings = settings
        self.github = github

    def publish_repository(self, repo_name: str, local_repo_dir: Path, description: str) -> PublishResult:
        if self.settings.dry_run:
            return PublishResult(
                repo_name=repo_name,
                repo_url=None,
                created=False,
                reason="dry_run",
            )

        private = self.settings.default_visibility.lower() != "public"
        created = self.github.create_repository(
            name=repo_name,
            description=description[:350],
            private=private,
            auto_init=False,
            license_template=self.settings.default_license,
        )
        if created.get("_exists"):
            return PublishResult(
                repo_name=repo_name,
                repo_url=None,
                created=False,
                reason="already_exists",
            )

        user = self.github.get_authenticated_user()
        owner = self.settings.github_owner or user.get("login")
        if not owner:
            return PublishResult(repo_name=repo_name, repo_url=None, created=False, reason="missing_owner")

        file_paths = sorted(path for path in local_repo_dir.rglob("*") if path.is_file())
        for file_path in file_paths:
            rel = file_path.relative_to(local_repo_dir).as_posix()
            self.github.create_or_update_file(
                owner=owner,
                repo=repo_name,
                path=rel,
                content_base64=encode_file_base64(file_path),
                message=f"chore: initialize {rel}",
            )

        repo_url = created.get("html_url")
        return PublishResult(repo_name=repo_name, repo_url=repo_url, created=True, reason="published")
