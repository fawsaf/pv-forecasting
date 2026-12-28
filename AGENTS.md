# AGENTS.md

## Project
Solar PV expansion forecasting for ENERVIE supply area, NRW, and Germany.
Python 3, pandas, statsmodels, pytest.

## Conventions
- Put Python code in `src/forecasting/`
- Put pytest tests in `tests/`
- Never modify or commit files in `data/raw/`.
- Read-only inspection of `data/raw/` is permitted only when explicitly required by an approved OpenSpec task.
- Never print or expose `.env` contents. Do not read, modify, or commit `.env`.
- Never commit raw or locally generated datasets.

## Workflow
- No code changes without an approved OpenSpec change.
- Follow the approved OpenSpec proposal, design, specifications, and tasks.
- Work on one task at a time.
- Do not modify unrelated existing functionality.
- Run `pytest -q` after every implementation task.
- Report commands executed, files changed, test results, and any unresolved issues.
- Stop and ask for clarification when requirements are ambiguous.
- Never push to a remote Git repository without explicit user authorization.
