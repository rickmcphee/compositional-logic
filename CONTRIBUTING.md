# Contributing

This project is developed AI-first: an agent usually writes the change and a
person reviews it. The rules are the same for both, and [CLAUDE.md](CLAUDE.md)
holds them.

1. Open an issue for anything that changes the meaning of the language.
2. Branch from `main` and write a failing test first.
3. Run `ruff check . && ruff format --check . && mypy && python -m pytest`.
4. Open a pull request. It is squash merged once `ci` passes and review
   comments are resolved.

For local hooks: `pip install pre-commit && pre-commit install`.

## Repository settings

Branch protection and merge settings live in `.github/settings/`. An admin
applies them with `scripts/configure-repo.sh`. `main` then accepts only squash
merged pull requests with a passing `ci` check and no unresolved comments.
No approval is required, so a sole maintainer can merge their own.
