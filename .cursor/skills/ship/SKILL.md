---
name: ship
description: Execute professional code delivery to GitHub with quality gates, documentation updates, secret checks, safe commit hygiene, and CI monitoring. Use when the user asks to ship, release, merge, create PRs, or finalize changes.
---

# Ship

## Goal
Deliver changes safely and professionally without bypassing quality or security controls.

## Workflow
1. **Sync and inspect**
   - Check branch status and pending diffs.
   - Confirm target branch strategy (default: feature branch -> PR -> develop/main policy).
2. **Run full quality gates**
   - Run lint, format checks, typing, and full test suite.
   - Stop on first failing gate and fix before continuing.
3. **Validate docs**
   - Update README/docs when behavior, configuration, tools, or architecture changed.
4. **Secret safety scan**
   - Ensure no credentials, tokens, private keys, or `.env` data are staged.
   - If uncertain, inspect staged hunks before commit.
5. **Commit professionally**
   - Stage intentionally.
   - Write concise commit message focused on why.
   - Never use `--no-verify`. Never disable hooks.
6. **Push and PR**
   - Push branch with upstream tracking.
   - Create or update PR with clear summary and test plan.
7. **Monitor CI**
   - Watch GitHub Actions/checks until green.
   - If red, fix and push follow-up commits.

## Safety rules
- Never force push to protected branches.
- Never commit secrets.
- Never skip pre-commit or test gates.
- Never delete `develop` branch during merge workflows.

## Default command checklist (Python/uv)
- `uv run ruff check .`
- `uv run ruff format --check .`
- `uv run mypy src tests`
- `uv run pytest`
- `uv run pre-commit run --all-files`

## PR template
Use this shape for PR body:

```markdown
## Summary
- What changed
- Why it changed
- Impact/risk

## Test plan
- [x] Ruff check
- [x] Ruff format check
- [x] Mypy
- [x] Pytest
- [x] Pre-commit
```
