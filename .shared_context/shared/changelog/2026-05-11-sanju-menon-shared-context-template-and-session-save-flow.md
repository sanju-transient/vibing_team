# Changelog: shared-context-template-and-session-save-flow

- date: 2026-05-11
- author: sanju-menon
- changed files: 4

## What changed
Session covered: TeamContext upstream concepts; rebuilding minimal tc without OpenViking/git clone; moving package from src/ to .shared_context/teamcontext; uv + poethepoet tasks; install-uv scripts (bash, ps1, unified Python); README split and agent guardrails on root README; gh/eget/mise tradeoffs for bootstrap; user installed uv; uv sync --dev + tc init; IndentationError from leading spaces on every line—fixed all .py in teamcontext package; explained tc save writes changelog+candidate under .shared_context/shared/, and saving chat requires asking the agent to infer intent/decisions/summary then invoke tc.

## Team Session Context
- user intent (delta): Embed TeamContext-style shared context in vibing_team template: scope under .shared_context, uv+poe, installers, docs; clarify agent-mediated session save vs tc CLI.
- decisions: Use .shared_context for CLI code, agent files, shared markdown; root README stub + full doc in .shared_context/README.md; pyproject readme points there; prefer Astral official uv install on PowerShell; add install_uv.py, install-uv.sh, install-uv.ps1; fix accidental leading-space indentation in teamcontext/*.py; document that tc does not read chat—agent must run save with generated flags.

## Candidate generated
shared/candidates/2026-05-11-sanju-menon-pattern-shared-context-template-and-session-save-flow.md
