#!/usr/bin/env bash
# Apply the settings in .github/settings/ to the GitHub repository.
# Needs the GitHub CLI, signed in with admin rights: gh auth login
# Safe to run again after editing the JSON files.
set -euo pipefail

cd "$(dirname "$0")/.."
repo="$(gh repo view --json nameWithOwner --jq .nameWithOwner)"
settings=.github/settings

echo "Configuring $repo"
gh api -X PATCH "repos/$repo" --input "$settings/repository.json" >/dev/null

id="$(gh api "repos/$repo/rulesets" --jq '.[] | select(.name == "protect-main") | .id')"
if [ -n "$id" ]; then
  gh api -X PUT "repos/$repo/rulesets/$id" --input "$settings/protect-main.json" >/dev/null
else
  gh api -X POST "repos/$repo/rulesets" --input "$settings/protect-main.json" >/dev/null
fi

gh api -X PUT "repos/$repo/vulnerability-alerts"
gh api -X PUT "repos/$repo/automated-security-fixes"
gh api -X PUT "repos/$repo/private-vulnerability-reporting"
echo "Done."
