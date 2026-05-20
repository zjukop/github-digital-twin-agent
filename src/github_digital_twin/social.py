from __future__ import annotations

from dataclasses import dataclass

import requests

from .models import RepoIdea


@dataclass(frozen=True)
class SocialDraft:
    title: str
    body: str
    hashtags: list[str]


def build_x_draft(repo_name: str, repo_url: str | None, idea: RepoIdea) -> SocialDraft:
    hashtags = ["#opensource", "#github", "#buildinpublic", f"#{idea.niche.replace('-', '')}"]
    link = repo_url or f"https://github.com/<your-handle>/{repo_name}"
    body = (
        f"Just launched {repo_name}: {idea.pitch}\n\n"
        f"Built for {idea.target_users}.\n"
        f"Repo: {link}\n"
        f"{' '.join(hashtags)}"
    )
    return SocialDraft(title=repo_name, body=body, hashtags=hashtags)


class SocialPublisher:
    def __init__(self, webhook_url: str | None = None) -> None:
        self.webhook_url = webhook_url

    def publish(self, draft: SocialDraft) -> bool:
        if not self.webhook_url:
            return False
        response = requests.post(
            self.webhook_url,
            json={
                "title": draft.title,
                "body": draft.body,
                "hashtags": draft.hashtags,
            },
            timeout=10,
        )
        response.raise_for_status()
        return True
