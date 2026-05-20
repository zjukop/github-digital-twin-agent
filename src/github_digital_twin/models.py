from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class TrendRepo:
    full_name: str
    name: str
    owner: str
    description: str
    html_url: str
    stargazers_count: int
    forks_count: int
    open_issues_count: int
    language: str | None
    topics: list[str]
    created_at: datetime
    updated_at: datetime


@dataclass(frozen=True)
class RepoIdea:
    title: str
    slug: str
    pitch: str
    target_users: str
    key_features: list[str]
    score: float
    source_repos: list[TrendRepo]
    niche: str


@dataclass(frozen=True)
class PublishResult:
    repo_name: str
    repo_url: str | None
    created: bool
    reason: str


@dataclass(frozen=True)
class ContributionTarget:
    repo_full_name: str
    issue_number: int
    issue_title: str
    issue_url: str
    rationale: str


@dataclass(frozen=True)
class GrowthSnapshot:
    repo_name: str
    repo_url: str
    stars: int
    forks: int
    watchers: int
