# vibing_team — shared context guide

> **Convention:** command examples assume your shell’s **current working directory is the repository root** (parent of `.shared_context/`).

A **Git-friendly team template** for vibe-coding the same codebase without context drift. It embeds a small **`tc` CLI** (TeamContext-style workflow) so decisions and session context live in the repo as Markdown, not only in chat history.

This layout is inspired by [TeamContext](https://github.com/hzhou9/TeamContext); this repo vendors a **minimal** implementation focused on **local files + `uv`**, without cloning OpenViking.

---

## Why `.shared_context/`?

Everything for **shared context + the `tc` tool** lives under **`.shared_context/`** so your real application can use a top-level `src/` (or any layout) without mixing “team memory” into app code.

| Area | Role |
|------|------|
| `.shared_context/teamcontext/` | Embedded Python package that implements `tc` |
| `.shared_context/install_uv.py` | **Same command on Windows, macOS, and Linux** (needs Python on PATH) |
| `.shared_context/install-uv.sh` | Optional helper (macOS / Linux / WSL / Git Bash) |
| `.shared_context/install-uv.ps1` | Optional helper on **Windows PowerShell** without Python |
| `.shared_context/shared/` | **Committed** team Markdown (`decisions/`, `patterns/`, `runbooks/`, `changelog/`, `candidates/`) |
| `.shared_context/agent/` | **Committed** after `tc init`: bootstrap prompt, workflow, intent mapping |
| `.shared_context/config.yaml` | **Committed** context config (created on init) |
| `.shared_context/TEAMCONTEXT_AGENT_RULES.md` | **Committed** guardrails for LLM sessions (created on init) |
| `.shared_context/state/`, `index/`, `sessions/` | **Gitignored** local sync/index/session scratch |

---

## Python version

- **Required:** Python **3.10+** (`requires-python` in `pyproject.toml` at repo root).
- **Recommended:** **3.12** (good default with `uv`).

Pin for the whole team (optional):

```bash
uv python install 3.12
echo 3.12 > .python-version
```

---

## Install `uv`

### One command (Windows, macOS, Linux)

From the **repository root**, if you already have **Python 3** on `PATH`:

```bash
python .shared_context/install_uv.py
```

On some Windows setups the launcher is `py` instead of `python`:

```bash
py -3 .shared_context/install_uv.py
```

This script runs Astral’s official **Windows** or **Unix** installer for you; you do **not** need Rust.

### If you have no Python yet

Prefer a **standalone** install (no `pip` bootstrap for `uv`):

- **Windows (PowerShell):**

  ```powershell
  powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\.shared_context\install-uv.ps1
  ```

  Or: `irm https://astral.sh/uv/install.ps1 | iex`

- **macOS / Linux / WSL / Git Bash:**

  ```bash
  bash .shared_context/install-uv.sh
  ```

- **Windows (WinGet):** `winget install astral-sh.uv` (name may vary; run `winget search uv` if needed).

---

## First-time setup (any machine)

From the **repository root**:

```bash
uv sync --dev
uv run tc init
```

That creates `.shared_context/agent/`, `.shared_context/shared/` subfolders, `.shared_context/config.yaml`, `.shared_context/TEAMCONTEXT_AGENT_RULES.md`, updates `.gitignore` for local-only paths, and runs an initial sync.

Verify:

```bash
uv run tc status
uv run tc sync --json
```

---

## Onboarding

### Founder / first person on a new repo from this template

1. Complete **First-time setup** above.
2. Paste **`.shared_context/agent/bootstrap_prompt.md`** into your LLM tool as the first message (or system/session instruction) when you start coding.
3. When you have real intent + decisions to capture, save context (see **Save a check-in** below).
4. Commit and push what should be shared, for example:

   ```bash
   git add .shared_context
   git commit -m "chore: initialize shared context"
   git push
   ```

### New teammate (after `git pull`)

1. `uv sync --dev`
2. `uv run tc init` (safe if already initialized; refreshes layout)
3. `uv run tc sync` (or `tc sync --json` for agents)
4. Paste **`.shared_context/agent/bootstrap_prompt.md`** at **session start** before coding.

---

## Daily workflow

### After `git pull`

```bash
uv run tc sync
```

Machine-readable output (for tools/agents):

```bash
uv run tc sync --json
```

### Session start (everyone)

Open **`.shared_context/agent/bootstrap_prompt.md`** and paste it into your LLM session. It tells the agent which paths to read and how to behave (aligned with **`.shared_context/TEAMCONTEXT_AGENT_RULES.md`**). Paths in that file are **repo-relative** (e.g. `.shared_context/...`), not machine-specific absolute paths. Running **`tc sync`** refreshes the bootstrap file after pulls.

### Save a check-in (changelog + candidate)

Captures **intent** and **decisions** (and optional topic/summary) into `.shared_context/shared/changelog/` and `.shared_context/shared/candidates/`:

```bash
uv run tc agent save --changes-source uncommitted --intent "what changed in intent" --decisions "what we decided"
```

Or with **poethepoet**:

```bash
uv run poe tc-save -p intent="what changed in user intent" -p decisions="what we decided"
```

---

## Poe tasks (optional)

| Task | What it runs |
|------|----------------|
| `uv run poe install` | `uv sync --dev` |
| `uv run poe tc-init` | `uv run tc init` |
| `uv run poe tc-sync` | `uv run tc sync` |
| `uv run poe tc-sync-json` | `uv run tc sync --json` |
| `uv run poe tc-status` | `uv run tc status` |
| `uv run poe tc-save` | `tc agent save …` (pass `-p intent="..." -p decisions="..."`) |

---

## Advanced: custom context root

By default the CLI uses **`.shared_context/`** under the repo root. To override (rare):

```bash
uv run tc init --context-root path/relative/to/repo
```

---

## What to commit vs ignore

**Commit** (team visibility, review in PRs):

- `.shared_context/shared/**/*.md` (decisions, patterns, runbooks, changelog, candidates)
- `.shared_context/agent/*` (bootstrap, workflow, intents)
- `.shared_context/config.yaml`
- `.shared_context/TEAMCONTEXT_AGENT_RULES.md`
- `.shared_context/teamcontext/` (embedded CLI)
- `.shared_context/install_uv.py`
- `.shared_context/install-uv.sh`
- `.shared_context/install-uv.ps1`
- This file: `.shared_context/README.md`
- `pyproject.toml`, `.python-version` (if you add one)

**Do not commit** (local machine; listed in `.gitignore` after `tc init`):

- `.shared_context/state/`
- `.shared_context/index/`
- `.shared_context/sessions/`

---

## Relationship to TeamContext upstream

Upstream [TeamContext](https://github.com/hzhou9/TeamContext) documents a broader workflow (OpenViking vendor, more commands). This template keeps a **small, file-first** subset under **`.shared_context/`** so your product code stays separate.

If you want parity with upstream paths (`.tc/`, `.viking/` at repo root), that would be a different layout; this template intentionally **scopes everything under `.shared_context/`**.
