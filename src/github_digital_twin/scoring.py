from __future__ import annotations

import re
from collections import Counter
from typing import Iterable

from .models import RepoIdea, TrendRepo

STOPWORDS = {
    "the",
    "and",
    "for",
    "with",
    "from",
    "into",
    "your",
    "that",
    "this",
    "tool",
    "using",
    "build",
    "open",
    "source",
}


def _tokenize(text: str) -> list[str]:
    tokens = re.findall(r"[a-zA-Z][a-zA-Z0-9\-]{2,}", text.lower())
    return [t for t in tokens if t not in STOPWORDS]


def pick_niche(repos: Iterable[TrendRepo]) -> tuple[str, list[str]]:
    topic_counter = Counter()
    word_counter = Counter()
    for repo in repos:
        for topic in repo.topics:
            topic_counter[topic.lower()] += 1
        word_counter.update(_tokenize(repo.description))
        if repo.language:
            word_counter[repo.language.lower()] += 1

    if topic_counter:
        niche = topic_counter.most_common(1)[0][0]
    elif word_counter:
        niche = word_counter.most_common(1)[0][0]
    else:
        niche = "automation"

    keywords = [word for word, _ in word_counter.most_common(5)]
    if not keywords:
        keywords = [niche, "starter", "boilerplate", "workflow", "ai"]
    return niche, keywords


def score_candidate(repo: TrendRepo, median_stars: float) -> float:
    stars_factor = min(repo.stargazers_count / max(median_stars, 1.0), 3.0) / 3.0
    forks_factor = min(repo.forks_count / max(repo.stargazers_count, 1), 1.0)
    issue_factor = min(repo.open_issues_count / 30.0, 1.0)
    recency_factor = 1.0

    description_bonus = 0.0
    lowered = repo.description.lower()
    for keyword in ("agent", "ai", "automation", "copilot", "workflow", "mcp"):
        if keyword in lowered:
            description_bonus += 0.03

    score = 0.58 * stars_factor + 0.22 * forks_factor + 0.12 * issue_factor + 0.08 * recency_factor + description_bonus
    return max(0.0, min(score, 1.0))


def _build_idea(top: list[TrendRepo], score: float, forced_niche: str | None = None) -> RepoIdea:
    niche, keywords = pick_niche(top)
    if forced_niche:
        niche = forced_niche
        if niche not in keywords:
            keywords = [niche, *keywords][:5]
    slug = f"{niche}-autokit".replace("_", "-").strip("-")
    title = f"{niche.title()} AutoKit"
    pitch = (
        f"A high-velocity starter for {niche} with opinionated automation, "
        f"benchmark-ready examples, and one-command setup."
    )
    target_users = "indie hackers, OSS maintainers, and dev tool builders"
    features = [
        f"prewired {keywords[0]} workflow templates",
        "plug-and-play CI and release automation",
        "benchmark scripts and observability defaults",
        "clear contribution path for community growth",
    ]
    return RepoIdea(
        title=title,
        slug=slug,
        pitch=pitch,
        target_users=target_users,
        key_features=features,
        score=round(score, 3),
        source_repos=top,
        niche=niche,
    )


def generate_ideas(repos: list[TrendRepo], limit: int = 1) -> list[RepoIdea]:
    if not repos:
        return []
    stars = sorted(r.stargazers_count for r in repos)
    median = float(stars[len(stars) // 2])
    scored = sorted(
        ((repo, score_candidate(repo, median)) for repo in repos),
        key=lambda x: x[1],
        reverse=True,
    )
    top_repos = [pair[0] for pair in scored[: min(10, len(scored))]]
    top_scores = [pair[1] for pair in scored[: min(10, len(scored))]]
    base_score = sum(top_scores) / max(len(top_scores), 1)

    ideas: list[RepoIdea] = []
    seen_niches: set[str] = set()

    primary_window = top_repos[: min(5, len(top_repos))]
    primary = _build_idea(primary_window, base_score)
    ideas.append(primary)
    seen_niches.add(primary.niche)

    for repo, repo_score in scored[1:]:
        niche = (repo.language or "").lower() or (repo.topics[0].lower() if repo.topics else "")
        if not niche or niche in seen_niches:
            continue
        related = [r for r in top_repos if (r.language or "").lower() == niche or niche in [t.lower() for t in r.topics]]
        if not related:
            related = [repo]
        idea_score = min(1.0, (repo_score + base_score) / 2)
        ideas.append(_build_idea(related[:5], idea_score, forced_niche=niche))
        seen_niches.add(niche)
        if len(ideas) >= max(1, limit):
            break

    return ideas[: max(1, limit)]


def generate_idea(repos: list[TrendRepo]) -> RepoIdea | None:
    ideas = generate_ideas(repos, limit=1)
    return ideas[0] if ideas else None
