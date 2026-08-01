---
description: Run the full pre-PR quality gate (format, lint, types, tests, coverage)
---

Run the project's quality gate and report results. Do not fix anything yet —
report first, then ask which failures to address.

1. `ruff format --check .`
2. `ruff check .`
3. `mypy coverage_control`
4. `pytest -m "not slow" --cov=coverage_control --cov-report=term-missing`
5. `mkdocs build --strict` — only if files under `docs/` or docstrings changed.

If a tool is not installed yet, say so and skip it rather than failing the run
— the tooling config lands in v0.2 (see `docs/DEVELOPMENT_PLAN.md` §4).

Report as a table: check, pass/fail, and the specific failures. Call out
explicitly whether overall coverage is at or above the 85% floor, and whether
`core/`, `partition/`, `control/`, and `kinematics/` are at or above 90%.
