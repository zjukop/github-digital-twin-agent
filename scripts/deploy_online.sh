#!/usr/bin/env bash

set -euo pipefail

if ! command -v gh >/dev/null 2>&1; then
  echo "gh CLI is required." >&2
  exit 1
fi

if ! command -v git >/dev/null 2>&1; then
  echo "git is required." >&2
  exit 1
fi

: "${DEPLOY_REPO_NAME:=github-digital-twin-agent}"
: "${DEPLOY_REPO_VISIBILITY:=public}"
: "${DEPLOY_DEFAULT_BRANCH:=main}"
: "${DEPLOY_REMOTE_STATE_REPO:=github-digital-twin-state}"

if [[ -z "${DEPLOY_GITHUB_TOKEN:-}" ]]; then
  echo "Missing DEPLOY_GITHUB_TOKEN env." >&2
  exit 1
fi

export GITHUB_TOKEN="${DEPLOY_GITHUB_TOKEN}"

account="$(gh api user --jq '.login')"
repo_full="${account}/${DEPLOY_REPO_NAME}"

if gh api "repos/${repo_full}" >/dev/null 2>&1; then
  echo "Repo exists: ${repo_full}"
else
  echo "Creating repo: ${repo_full}"
  gh repo create "${repo_full}" "--${DEPLOY_REPO_VISIBILITY}" --description "7x24 GitHub digital twin agent" --confirm
fi

if [[ ! -d ".git" ]]; then
  git init
fi

git add .
if git diff --cached --quiet; then
  echo "No staged changes to commit."
else
  git commit -m "chore: bootstrap github digital twin"
fi

if git remote get-url origin >/dev/null 2>&1; then
  git remote set-url origin "https://github.com/${repo_full}.git"
else
  git remote add origin "https://github.com/${repo_full}.git"
fi

git branch -M "${DEPLOY_DEFAULT_BRANCH}"
git push -u origin "${DEPLOY_DEFAULT_BRANCH}" --force

echo "Setting GitHub Actions secrets..."
printf "%s" "${DEPLOY_GITHUB_TOKEN}" | gh secret set GDT_GITHUB_TOKEN --repo "${repo_full}"
if [[ -n "${DEPLOY_OPENAI_API_KEY:-}" ]]; then
  printf "%s" "${DEPLOY_OPENAI_API_KEY}" | gh secret set OPENAI_API_KEY --repo "${repo_full}"
else
  echo "DEPLOY_OPENAI_API_KEY not provided, workflow will run in fallback mode (rules/auto)."
fi
if [[ -n "${DEPLOY_OPENAI_BASE_URL:-}" ]]; then
  printf "%s" "${DEPLOY_OPENAI_BASE_URL}" | gh secret set OPENAI_BASE_URL --repo "${repo_full}"
fi
printf "%s" "${DEPLOY_REMOTE_STATE_REPO}" | gh secret set GDT_REMOTE_STATE_REPO --repo "${repo_full}"
printf "%s" "true" | gh secret set GDT_CONTRIBUTION_DRY_RUN --repo "${repo_full}"

echo "Triggering workflow..."
gh workflow run "digital-twin.yml" --repo "${repo_full}" --ref "${DEPLOY_DEFAULT_BRANCH}"
echo "Done. Use: gh run list --repo ${repo_full} --workflow digital-twin.yml"
