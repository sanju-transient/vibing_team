# Shared Context Agent Workflow

Policy:
- Human runs only `tc init`.
- All other context commands must be run by the agent.

If user says "sync latest context": run `tc sync --json`.
If user says "save recent context to tc": run `tc agent save --changes-source uncommitted --intent "..." --decisions "..."`.

Post-execution response contract:
- tc_command: <exact command>
- exit_code: <code>
- result: <key output>
