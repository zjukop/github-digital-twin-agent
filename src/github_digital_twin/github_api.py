from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any
import base64

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from .models import TrendRepo


class GitHubClient:
    def __init__(self, token: str, timeout: int = 20) -> None:
        self._timeout = timeout
        self._session = requests.Session()
        retry = Retry(
            total=4,
            connect=4,
            read=4,
            backoff_factor=1.5,
            status_forcelist=(429, 500, 502, 503, 504),
            allowed_methods=frozenset({"GET", "POST", "PUT"}),
            raise_on_status=False,
        )
        adapter = HTTPAdapter(max_retries=retry)
        self._session.mount("https://", adapter)
        self._session.mount("http://", adapter)
        self._session.headers.update(
            {
                "Accept": "application/vnd.github+json",
                "Authorization": f"Bearer {token}",
                "User-Agent": "github-digital-twin/0.1",
                "X-GitHub-Api-Version": "2022-11-28",
            }
        )

    def get_authenticated_user(self) -> dict[str, Any]:
        response = self._session.get("https://api.github.com/user", timeout=self._timeout)
        response.raise_for_status()
        return response.json()

    def search_trending_repos(self, since_hours: int, per_page: int = 50) -> list[TrendRepo]:
        now = datetime.now(timezone.utc)
        since = now - timedelta(hours=since_hours)
        created_filter = since.strftime("%Y-%m-%dT%H:%M:%SZ")
        query = f"created:>={created_filter}"

        response = self._session.get(
            "https://api.github.com/search/repositories",
            params={
                "q": query,
                "sort": "stars",
                "order": "desc",
                "per_page": max(1, min(per_page, 100)),
            },
            timeout=self._timeout,
        )
        response.raise_for_status()
        payload = response.json()
        items = payload.get("items", [])
        return [self._to_trend_repo(item) for item in items]

    def create_repository(
        self,
        name: str,
        description: str,
        homepage: str | None = None,
        private: bool = False,
        auto_init: bool = False,
        license_template: str | None = "mit",
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "name": name,
            "description": description,
            "private": private,
            "auto_init": auto_init,
        }
        if homepage:
            payload["homepage"] = homepage
        if license_template:
            payload["license_template"] = license_template

        response = self._session.post(
            "https://api.github.com/user/repos",
            json=payload,
            timeout=self._timeout,
        )
        if response.status_code == 422:
            return {"_exists": True, "data": response.json()}
        response.raise_for_status()
        return response.json()

    def create_or_update_file(
        self,
        owner: str,
        repo: str,
        path: str,
        content_base64: str,
        message: str,
        branch: str | None = None,
        sha: str | None = None,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "message": message,
            "content": content_base64,
        }
        if branch:
            payload["branch"] = branch
        if sha:
            payload["sha"] = sha

        response = self._session.put(
            f"https://api.github.com/repos/{owner}/{repo}/contents/{path}",
            json=payload,
            timeout=self._timeout,
        )
        response.raise_for_status()
        return response.json()

    def list_owned_repos(self, owner: str, visibility: str = "all", per_page: int = 100) -> list[dict[str, Any]]:
        items: list[dict[str, Any]] = []
        page = 1
        while True:
            response = self._session.get(
                f"https://api.github.com/users/{owner}/repos",
                params={
                    "type": "owner",
                    "sort": "updated",
                    "direction": "desc",
                    "per_page": max(1, min(per_page, 100)),
                    "page": page,
                },
                timeout=self._timeout,
            )
            response.raise_for_status()
            chunk = response.json()
            if not isinstance(chunk, list) or not chunk:
                break
            if visibility in {"public", "private"}:
                chunk = [r for r in chunk if bool(r.get("private")) == (visibility == "private")]
            items.extend(chunk)
            if len(chunk) < per_page:
                break
            page += 1
            if page > 10:
                break
        return items

    def count_repos_created_today(
        self,
        owner: str,
        name_prefix: str,
        visibility: str = "all",
    ) -> int:
        repos = self.list_owned_repos(owner=owner, visibility=visibility)
        date_key = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        prefix = name_prefix.lower()
        count = 0
        for repo in repos:
            created = str(repo.get("created_at", ""))
            name = str(repo.get("name", "")).lower()
            if created.startswith(date_key) and (not prefix or name.startswith(prefix)):
                count += 1
        return count

    def list_repo_names(self, owner: str, visibility: str = "all") -> set[str]:
        repos = self.list_owned_repos(owner=owner, visibility=visibility)
        return {str(r.get("name", "")).lower() for r in repos if r.get("name")}

    def search_recent_issues(self, query: str, per_page: int = 20) -> list[dict[str, Any]]:
        response = self._session.get(
            "https://api.github.com/search/issues",
            params={
                "q": query,
                "sort": "updated",
                "order": "desc",
                "per_page": max(1, min(per_page, 100)),
            },
            timeout=self._timeout,
        )
        response.raise_for_status()
        payload = response.json()
        items = payload.get("items", [])
        return [item for item in items if "pull_request" not in item]

    def create_issue_comment(self, repo_full_name: str, issue_number: int, body: str) -> dict[str, Any]:
        response = self._session.post(
            f"https://api.github.com/repos/{repo_full_name}/issues/{issue_number}/comments",
            json={"body": body},
            timeout=self._timeout,
        )
        response.raise_for_status()
        return response.json()

    def get_repo_metrics(self, repo_full_name: str) -> dict[str, Any]:
        response = self._session.get(
            f"https://api.github.com/repos/{repo_full_name}",
            timeout=self._timeout,
        )
        response.raise_for_status()
        return response.json()

    def list_issue_comments(self, repo_full_name: str, issue_number: int, per_page: int = 100) -> list[dict[str, Any]]:
        response = self._session.get(
            f"https://api.github.com/repos/{repo_full_name}/issues/{issue_number}/comments",
            params={"per_page": max(1, min(per_page, 100))},
            timeout=self._timeout,
        )
        response.raise_for_status()
        payload = response.json()
        return payload if isinstance(payload, list) else []

    def get_file_content(self, owner: str, repo: str, path: str, branch: str | None = None) -> dict[str, Any] | None:
        params: dict[str, Any] = {}
        if branch:
            params["ref"] = branch
        response = self._session.get(
            f"https://api.github.com/repos/{owner}/{repo}/contents/{path}",
            params=params or None,
            timeout=self._timeout,
        )
        if response.status_code == 404:
            return None
        response.raise_for_status()
        payload = response.json()
        return payload if isinstance(payload, dict) else None

    @staticmethod
    def decode_content_blob(content_blob: dict[str, Any]) -> str:
        encoded = str(content_blob.get("content", "")).replace("\n", "")
        if not encoded:
            return ""
        return base64.b64decode(encoded).decode("utf-8")

    @staticmethod
    def _to_trend_repo(item: dict[str, Any]) -> TrendRepo:
        return TrendRepo(
            full_name=item.get("full_name", ""),
            name=item.get("name", ""),
            owner=item.get("owner", {}).get("login", ""),
            description=item.get("description") or "",
            html_url=item.get("html_url", ""),
            stargazers_count=item.get("stargazers_count", 0),
            forks_count=item.get("forks_count", 0),
            open_issues_count=item.get("open_issues_count", 0),
            language=item.get("language"),
            topics=item.get("topics") or [],
            created_at=datetime.fromisoformat(item.get("created_at", "").replace("Z", "+00:00")),
            updated_at=datetime.fromisoformat(item.get("updated_at", "").replace("Z", "+00:00")),
        )
