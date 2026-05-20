from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timezone
from hashlib import sha256

from openai import OpenAI

from .models import RepoIdea, TrendRepo


@dataclass(frozen=True)
class BrainResult:
    ideas: list[RepoIdea]
    used_model: str


def _repo_to_prompt_block(repo: TrendRepo) -> dict[str, object]:
    return {
        "full_name": repo.full_name,
        "description": repo.description,
        "stars": repo.stargazers_count,
        "forks": repo.forks_count,
        "issues": repo.open_issues_count,
        "language": repo.language,
        "topics": repo.topics,
        "url": repo.html_url,
    }


def _normalize_slug(text: str) -> str:
    raw = text.strip().lower().replace("_", "-")
    allowed = []
    for ch in raw:
        if ch.isalnum() or ch == "-":
            allowed.append(ch)
        elif ch.isspace():
            allowed.append("-")
    normalized = "".join(allowed).strip("-")
    while "--" in normalized:
        normalized = normalized.replace("--", "-")
    return normalized[:60] or "trend-autokit"


class AIBrain:
    def __init__(self, api_key: str, model: str, base_url: str | None = None) -> None:
        if base_url:
            self.client = OpenAI(api_key=api_key, base_url=base_url)
        else:
            self.client = OpenAI(api_key=api_key)
        self.model = model

    def generate_ideas(self, trend_repos: list[TrendRepo], limit: int = 1) -> BrainResult:
        safe_limit = max(1, min(limit, 3))
        repo_blocks = [_repo_to_prompt_block(r) for r in trend_repos[:20]]
        today = datetime.now(timezone.utc).strftime("%Y-%m-%d")

        schema = {
            "type": "object",
            "properties": {
                "ideas": {
                    "type": "array",
                    "minItems": 1,
                    "maxItems": safe_limit,
                    "items": {
                        "type": "object",
                        "properties": {
                            "title": {"type": "string"},
                            "slug": {"type": "string"},
                            "pitch": {"type": "string"},
                            "target_users": {"type": "string"},
                            "key_features": {
                                "type": "array",
                                "minItems": 3,
                                "maxItems": 6,
                                "items": {"type": "string"},
                            },
                            "score": {"type": "number", "minimum": 0, "maximum": 1},
                            "niche": {"type": "string"},
                            "source_repo_names": {
                                "type": "array",
                                "minItems": 1,
                                "maxItems": 5,
                                "items": {"type": "string"},
                            },
                        },
                        "required": [
                            "title",
                            "slug",
                            "pitch",
                            "target_users",
                            "key_features",
                            "score",
                            "niche",
                            "source_repo_names",
                        ],
                        "additionalProperties": False,
                    },
                }
            },
            "required": ["ideas"],
            "additionalProperties": False,
        }

        response = self.client.responses.create(
            model=self.model,
            instructions=(
                "You are an elite open-source growth strategist. "
                "Return only valid JSON matching the provided schema."
            ),
            input=(
                f"Date(UTC): {today}\n"
                "Task: Based on trending repositories, propose high-probability viral open-source repo ideas.\n"
                "Constraints:\n"
                "- ideas must be buildable in <= 7 days by one engineer\n"
                "- avoid clones without differentiation\n"
                "- optimize for GitHub stars and shareability\n"
                f"- return up to {safe_limit} ideas\n\n"
                f"Trend dataset JSON:\n{json.dumps(repo_blocks, ensure_ascii=False)}"
            ),
            text={
                "format": {
                    "type": "json_schema",
                    "name": "repo_ideas",
                    "strict": True,
                    "schema": schema,
                }
            },
            store=False,
            prompt_cache_key=sha256(f"{today}:{repo_blocks}".encode("utf-8")).hexdigest()[:32],
            reasoning={"effort": "medium"},
        )

        payload = json.loads(response.output_text)
        raw_ideas = payload.get("ideas", [])
        by_name = {r.full_name.lower(): r for r in trend_repos}
        fallback = trend_repos[:5]

        ideas: list[RepoIdea] = []
        for raw in raw_ideas:
            source_repos: list[TrendRepo] = []
            for name in raw.get("source_repo_names", []):
                repo = by_name.get(str(name).lower())
                if repo:
                    source_repos.append(repo)
            if not source_repos:
                source_repos = fallback

            ideas.append(
                RepoIdea(
                    title=str(raw["title"]).strip(),
                    slug=_normalize_slug(str(raw["slug"])),
                    pitch=str(raw["pitch"]).strip(),
                    target_users=str(raw["target_users"]).strip(),
                    key_features=[str(x).strip() for x in raw["key_features"]][:6],
                    score=max(0.0, min(float(raw["score"]), 1.0)),
                    source_repos=source_repos,
                    niche=str(raw["niche"]).strip(),
                )
            )
        return BrainResult(ideas=ideas, used_model=self.model)

    def generate_repo_files(self, idea: RepoIdea) -> dict[str, str]:
        schema = {
            "type": "object",
            "properties": {
                "files": {
                    "type": "array",
                    "minItems": 3,
                    "maxItems": 10,
                    "items": {
                        "type": "object",
                        "properties": {
                            "path": {"type": "string"},
                            "content": {"type": "string"},
                        },
                        "required": ["path", "content"],
                        "additionalProperties": False,
                    },
                }
            },
            "required": ["files"],
            "additionalProperties": False,
        }

        prompt = {
            "title": idea.title,
            "slug": idea.slug,
            "pitch": idea.pitch,
            "target_users": idea.target_users,
            "niche": idea.niche,
            "features": idea.key_features,
            "sources": [r.full_name for r in idea.source_repos],
        }

        response = self.client.responses.create(
            model=self.model,
            instructions=(
                "You generate concise, production-minded starter repositories. "
                "Return only valid JSON schema output."
            ),
            input=(
                "Create minimal repository files for this idea.\n"
                "Must include: README.md, pyproject.toml, src/<package>/main.py, tests/test_smoke.py.\n"
                "Use Python 3.11+, keep content short and runnable.\n"
                f"Idea JSON:\n{json.dumps(prompt, ensure_ascii=False)}"
            ),
            text={
                "format": {
                    "type": "json_schema",
                    "name": "repo_files",
                    "strict": True,
                    "schema": schema,
                }
            },
            store=False,
            reasoning={"effort": "low"},
        )
        payload = json.loads(response.output_text)
        output: dict[str, str] = {}
        for item in payload.get("files", []):
            path = str(item.get("path", "")).strip()
            content = str(item.get("content", ""))
            if path:
                output[path] = content
        return output
