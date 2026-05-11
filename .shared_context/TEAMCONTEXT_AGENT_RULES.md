# TeamContext Agent Rules

Persistent guardrails for LLM coding sessions in this repository.

## Always Read First
- `agent/bootstrap_prompt.md` (in this folder)
- `agent/workflow.md` (in this folder)
- `agent/intents.json` (in this folder)

## Human vs Agent Rule
- Human should run only `tc init`.
- All other TeamContext operations must be executed by the LLM agent.

## Intent Mapping
- `save context` / `save recent context to tc` -> run `tc agent save` with semantic fields.
- `sync context` / `sync latest context` -> run `tc agent run "sync latest context"`.

## Execution Contract
- Execute mapped `tc` command immediately; do not only print command text.
- Do not claim context was saved/synced unless a `tc` command actually ran.

## Save Contract
- Save must capture non-code discussion context from this session.
- Required: `--intent` and `--decisions` must be real (no placeholders).
- Never ask user to manually type these fields; agent must generate them from discussion.
