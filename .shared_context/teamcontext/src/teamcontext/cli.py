from __future__ import annotations

import argparse
import getpass
import json
import re
import subprocess
import sys
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Any

import yaml

from teamcontext import __version__
from teamcontext.engine import FallbackEngine


class TcError(RuntimeError):
    """Domain error for user-facing command failures."""


@dataclass(frozen=True)
class TcPaths:
    repo_root: Path
    context_root: Path
    config_path: Path
    state_dir: Path
    agent_dir: Path
    shared_dir: Path
    sessions_dir: Path
    index_dir: Path
    rules_path: Path

    @classmethod
    def for_repo(cls, repo_root: Path, context_root: Path) -> "TcPaths":
        return cls(
            repo_root=repo_root,
            context_root=context_root,
            config_path=context_root / "config.yaml",
            state_dir=context_root / "state",
            agent_dir=context_root / "agent",
            shared_dir=context_root / "shared",
            sessions_dir=context_root / "sessions",
            index_dir=context_root / "index",
            rules_path=context_root / "TEAMCONTEXT_AGENT_RULES.md",
        )


def _run(cmd: list[str], cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(cmd, cwd=str(cwd) if cwd else None, check=False, capture_output=True, text=True)


def _resolve_repo_root(project_root: str | None) -> Path:
    return Path(project_root).resolve() if project_root else Path.cwd().resolve()


def _resolve_context_root(repo_root: Path, context_root_arg: str | None) -> Path:
    if context_root_arg:
        p = Path(context_root_arg)
        return (repo_root / p).resolve() if not p.is_absolute() else p.resolve()
    return (repo_root / ".shared_context").resolve()


def _project_root_from_args(args: argparse.Namespace) -> str | None:
    local = getattr(args, "project_root_local", None)
    if local:
        return local
    return getattr(args, "project_root", None)


def _ensure_base_dirs(paths: TcPaths) -> None:
    dirs = [
        paths.context_root,
        paths.state_dir,
        paths.agent_dir,
        paths.shared_dir,
        paths.sessions_dir,
        paths.index_dir,
        paths.shared_dir / "decisions",
        paths.shared_dir / "patterns",
        paths.shared_dir / "runbooks",
        paths.shared_dir / "candidates",
        paths.shared_dir / "changelog",
    ]
    for d in dirs:
        d.mkdir(parents=True, exist_ok=True)


def _gitignore_lines(context_root_rel: str) -> list[str]:
    base = context_root_rel.rstrip("/\\")
    return [
        f"{base}/state/",
        f"{base}/index/",
        f"{base}/sessions/",
    ]


def _merge_gitignore(repo_root: Path, context_root: Path) -> tuple[bool, list[str]]:
    gitignore = repo_root / ".gitignore"
    existing = gitignore.read_text(encoding="utf-8").splitlines() if gitignore.exists() else []
    rel = str(context_root.relative_to(repo_root)).replace("\\", "/")
    to_add = [line for line in _gitignore_lines(rel) if line not in existing]
    if not to_add:
        return False, []
    with gitignore.open("a", encoding="utf-8") as f:
        if existing and existing[-1] != "":
            f.write("\n")
        for line in to_add:
            f.write(f"{line}\n")
    return True, to_add


def _load_config(config_path: Path) -> dict[str, Any]:
    if not config_path.exists():
        return {}
    data = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    return data if isinstance(data, dict) else {}


def _write_config(config_path: Path, payload: dict[str, Any]) -> None:
    config_path.parent.mkdir(parents=True, exist_ok=True)
    config_path.write_text(yaml.safe_dump(payload, sort_keys=False), encoding="utf-8")


def _sync_state_path(paths: TcPaths) -> Path:
    return paths.state_dir / "sync_state.json"


def _load_sync_state(paths: TcPaths) -> dict[str, float]:
    p = _sync_state_path(paths)
    if not p.exists():
        return {}
    data = json.loads(p.read_text(encoding="utf-8"))
    files = data.get("files", {})
    return files if isinstance(files, dict) else {}


def _write_sync_state(paths: TcPaths, state: dict[str, float]) -> None:
    p = _sync_state_path(paths)
    payload = {"updated_at": datetime.utcnow().isoformat(timespec="seconds") + "Z", "files": state}
    p.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _collect_shared_files(shared_dir: Path) -> list[Path]:
    if not shared_dir.exists():
        return []
    return sorted([p for p in shared_dir.rglob("*.md") if p.is_file()])


def _slugify(text: str) -> str:
    value = re.sub(r"[^a-zA-Z0-9]+", "-", text.strip().lower()).strip("-")
    return value or "update"


def _is_context_meta_path(context_root: Path, repo_root: Path, path: str) -> bool:
    if not path:
        return True
    path_norm = path.replace("\\", "/")
    context_rel = str(context_root.relative_to(repo_root)).replace("\\", "/").rstrip("/")
    return path_norm.startswith(f"{context_rel}/")


def _git_uncommitted_diff(repo_root: Path, context_root: Path) -> tuple[list[str], list[str], list[str]] | None:
    if not (repo_root / ".git").exists():
        return None
    proc = _run(["git", "-C", str(repo_root), "status", "--porcelain"], cwd=repo_root)
    if proc.returncode != 0:
        return None

    added: set[str] = set()
    modified: set[str] = set()
    deleted: set[str] = set()
    for raw in proc.stdout.splitlines():
        if not raw:
            continue
        status = raw[:2]
        path_part = raw[3:].strip()
        if " -> " in path_part:
            path_part = path_part.split(" -> ", 1)[1].strip()
        path = path_part.strip('"')
        if not path or _is_context_meta_path(context_root, repo_root, path):
            continue
        if status == "??" or "A" in status:
            added.add(path)
            continue
        if "D" in status:
            deleted.add(path)
            continue
        modified.add(path)

    return sorted(added), sorted(modified), sorted(deleted)


def _write_rules(paths: TcPaths) -> Path:
    paths.rules_path.write_text(
        "\n".join(
            [
                "# TeamContext Agent Rules",
                "",
                "Persistent guardrails for LLM coding sessions in this repository.",
                "",
                "## Always Read First",
                "- `agent/bootstrap_prompt.md` (in this folder)",
                "- `agent/workflow.md` (in this folder)",
                "- `agent/intents.json` (in this folder)",
                "",
                "## Human vs Agent Rule",
                "- Human should run only `tc init`.",
                "- All other TeamContext operations must be executed by the LLM agent.",
                "",
                "## Intent Mapping",
                "- `save context` / `save recent context to tc` -> run `tc agent save` with semantic fields.",
                "- `sync context` / `sync latest context` -> run `tc agent run \"sync latest context\"`.",
                "",
                "## Execution Contract",
                "- Execute mapped `tc` command immediately; do not only print command text.",
                "- Do not claim context was saved/synced unless a `tc` command actually ran.",
                "",
                "## Save Contract",
                "- Save must capture non-code discussion context from this session.",
                "- Required: `--intent` and `--decisions` must be real (no placeholders).",
                "- Never ask user to manually type these fields; agent must generate them from discussion.",
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    return paths.rules_path


def _repo_rel_posix(repo_root: Path, path: Path) -> str:
    """Stable, portable path for docs: relative to repo root, forward slashes."""
    try:
        return path.resolve().relative_to(repo_root.resolve()).as_posix()
    except ValueError:
        return path.as_posix()


def _bootstrap_prompt(paths: TcPaths, sync_payload: dict[str, Any] | None = None) -> str:
    root = paths.repo_root
    lines = [
        "Read the following shared-context sources before coding.\n",
        "Paths are relative to the **repository root** (the directory that contains `.shared_context/`).\n\n",
    ]
    lines.append(f"- {_repo_rel_posix(root, paths.rules_path)}\n")
    lines.append(f"- {_repo_rel_posix(root, paths.shared_dir / 'decisions')}/\n")
    lines.append(f"- {_repo_rel_posix(root, paths.shared_dir / 'patterns')}/\n")
    lines.append(f"- {_repo_rel_posix(root, paths.shared_dir / 'runbooks')}/\n")
    lines.append(f"- {_repo_rel_posix(root, paths.index_dir / 'index.txt')}\n")
    if sync_payload:
        lines.append("Latest sync snapshot:\n")
        lines.append(
            f"- shared_files_scanned={sync_payload.get('shared_files_scanned', 0)} | "
            f"changed_files={sync_payload.get('changed_files', 0)} | "
            f"removed_files={sync_payload.get('removed_files', 0)}\n"
        )
    lines.append("If index.txt is missing, run `tc sync` first.\n")
    lines.append(
        'If decisions/patterns/runbooks are empty, report "no approved team context yet" and continue.\n'
    )
    lines.append("\nBefore coding, list:\n")
    lines.append("1) constraints/decisions you will follow,\n")
    lines.append("2) the exact paths you read (repo-relative like `.shared_context/...`, or absolute paths from your clone).\n")
    return "".join(lines).strip()


def _write_bootstrap_prompt_file(paths: TcPaths, sync_payload: dict[str, Any] | None = None) -> Path:
    paths.agent_dir.mkdir(parents=True, exist_ok=True)
    bootstrap_path = paths.agent_dir / "bootstrap_prompt.md"
    bootstrap_path.write_text(_bootstrap_prompt(paths, sync_payload) + "\n", encoding="utf-8")
    return bootstrap_path


def _write_agent_files(paths: TcPaths, sync_payload: dict[str, Any] | None = None) -> tuple[Path, Path, Path]:
    bootstrap_path = _write_bootstrap_prompt_file(paths, sync_payload)
    workflow_path = paths.agent_dir / "workflow.md"
    intents_path = paths.agent_dir / "intents.json"
    workflow_path.write_text(
        "\n".join(
            [
                "# Shared Context Agent Workflow",
                "",
                "Policy:",
                "- Human runs only `tc init`.",
                "- All other context commands must be run by the agent.",
                "",
                'If user says "sync latest context": run `tc sync --json`.',
                'If user says "save recent context to tc": run `tc agent save --changes-source uncommitted --intent \"...\" --decisions \"...\"`.',
                "",
                "Post-execution response contract:",
                "- tc_command: <exact command>",
                "- exit_code: <code>",
                "- result: <key output>",
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    intents_payload = {
        "version": 1,
        "default_mode": "execute",
        "rules": [
            {
                "intent": "sync latest context",
                "command": ["tc", "sync", "--json"],
                "execute_immediately": True,
            },
            {
                "intent": "sync context",
                "command": ["tc", "sync", "--json"],
                "execute_immediately": True,
            },
            {
                "intent": "save recent context to tc",
                "command": [
                    "tc",
                    "agent",
                    "save",
                    "--changes-source",
                    "uncommitted",
                    "--intent",
                    " ",
                    "--decisions",
                    " ",
                ],
                "execute_immediately": True,
            },
            {
                "intent": "save context",
                "command": [
                    "tc",
                    "agent",
                    "save",
                    "--changes-source",
                    "uncommitted",
                    "--intent",
                    " ",
                    "--decisions",
                    " ",
                ],
                "execute_immediately": True,
            },
        ],
    }
    intents_path.write_text(json.dumps(intents_payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return bootstrap_path, workflow_path, intents_path


def _run_sync(paths: TcPaths) -> dict[str, Any]:
    shared_files = _collect_shared_files(paths.shared_dir)
    before = _load_sync_state(paths)
    after: dict[str, float] = {}
    changed_paths: list[str] = []

    for p in shared_files:
        rel = str(p.relative_to(paths.context_root)).replace("\\", "/")
        mtime = p.stat().st_mtime
        after[rel] = mtime
        if rel not in before or before[rel] != mtime:
            changed_paths.append(rel)

    removed_paths = sorted(set(before) - set(after))
    _write_sync_state(paths, after)

    engine = FallbackEngine()
    engine_result = engine.index_shared_docs(shared_files, paths.context_root, paths.index_dir / "index.txt")

    payload: dict[str, Any] = {
        "ok": True,
        "shared_files_scanned": len(shared_files),
        "changed_files": len(changed_paths),
        "removed_files": len(removed_paths),
        "changed_paths": changed_paths,
        "removed_paths": removed_paths,
        "index_file": str(paths.index_dir / "index.txt"),
        "engine_message": engine_result.message,
    }
    payload["bootstrap_prompt"] = _bootstrap_prompt(paths, payload)
    (paths.state_dir / "last_sync.json").write_text(
        json.dumps({"generated_at": datetime.utcnow().isoformat(timespec="seconds") + "Z", **payload}, indent=2, sort_keys=True)
        + "\n",
        encoding="utf-8",
    )
    return payload


def cmd_init(args: argparse.Namespace) -> int:
    repo_root = _resolve_repo_root(_project_root_from_args(args))
    context_root = _resolve_context_root(repo_root, args.context_root)
    paths = TcPaths.for_repo(repo_root, context_root)
    _ensure_base_dirs(paths)

    config = _load_config(paths.config_path)
    if not config:
        config = {
            "repo_root": str(repo_root),
            "context_root": str(context_root),
            "paths": {
                "shared": str(paths.shared_dir.relative_to(context_root)),
                "sessions": str(paths.sessions_dir.relative_to(context_root)),
                "index": str(paths.index_dir.relative_to(context_root)),
            },
            "engine": {"name": "fallback"},
        }
        _write_config(paths.config_path, config)

    updated_ignore, added = _merge_gitignore(repo_root, context_root)
    init_sync_payload = _run_sync(paths)
    rules_path = _write_rules(paths)
    bootstrap_path, workflow_path, intents_path = _write_agent_files(paths, init_sync_payload)

    print(f"Initialized shared context in {context_root}")
    print(f"- teamcontext version: {__version__}")
    print(f"- config: {paths.config_path}")
    print(f"- agent bootstrap: {bootstrap_path}")
    print(f"- agent workflow: {workflow_path}")
    print(f"- agent intents: {intents_path}")
    print(f"- agent rules: {rules_path}")
    print(
        "- initial sync: "
        f"scanned={init_sync_payload['shared_files_scanned']}, "
        f"changed={init_sync_payload['changed_files']}, "
        f"removed={init_sync_payload['removed_files']}"
    )
    if updated_ignore:
        print(f"- .gitignore updated with: {', '.join(added)}")
    return 0


def cmd_sync(args: argparse.Namespace) -> int:
    repo_root = _resolve_repo_root(_project_root_from_args(args))
    context_root = _resolve_context_root(repo_root, args.context_root)
    paths = TcPaths.for_repo(repo_root, context_root)
    _ensure_base_dirs(paths)
    payload = _run_sync(paths)
    _write_bootstrap_prompt_file(paths, payload)
    if args.json:
        print(json.dumps(payload, indent=2, sort_keys=True))
        return 0
    print("Sync complete")
    print(f"- shared files scanned: {payload['shared_files_scanned']}")
    print(f"- changed files: {payload['changed_files']}")
    print(f"- removed files: {payload['removed_files']}")
    print(f"- local index: {payload['index_file']}")
    print(f"- engine: {payload['engine_message']}")
    print("Bootstrap prompt (paste into your LLM tool):")
    print(payload["bootstrap_prompt"])
    return 0


def _write_candidate(
    paths: TcPaths,
    kind: str,
    topic: str,
    summary: str,
    user: str,
    day: date,
    intent_delta: str,
    decisions: str,
) -> Path:
    slug = _slugify(topic)
    out = paths.shared_dir / "candidates" / f"{day.isoformat()}-{user}-{kind}-{slug}.md"
    out.write_text(
        "\n".join(
            [
                f"# Candidate: {kind}",
                "",
                f"- date: {day.isoformat()}",
                f"- author: {user}",
                f"- topic: {topic}",
                "",
                "## Summary",
                summary,
                "",
                "## Team Session Context",
                f"- user intent (delta): {intent_delta or 'n/a'}",
                f"- decisions: {decisions or 'n/a'}",
                "",
                "## Review Notes",
                "- pending review",
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    return out


def _write_changelog(
    paths: TcPaths,
    topic: str,
    summary: str,
    user: str,
    day: date,
    intent_delta: str,
    decisions: str,
    changed_count: int | None = None,
) -> tuple[Path, Path]:
    changelog_name = f"{day.isoformat()}-{user}-{_slugify(topic)}.md"
    changelog_path = paths.shared_dir / "changelog" / changelog_name
    candidate_path = _write_candidate(
        paths=paths,
        kind="pattern",
        topic=topic,
        summary=summary,
        user=user,
        day=day,
        intent_delta=intent_delta,
        decisions=decisions,
    )
    changed_line = f"- changed files: {changed_count}" if changed_count is not None else None
    body = [
        f"# Changelog: {topic}",
        "",
        f"- date: {day.isoformat()}",
        f"- author: {user}",
    ]
    if changed_line:
        body.append(changed_line)
    body.extend(
        [
            "",
            "## What changed",
            summary,
            "",
            "## Team Session Context",
            f"- user intent (delta): {intent_delta or 'n/a'}",
            f"- decisions: {decisions or 'n/a'}",
            "",
            "## Candidate generated",
            str(candidate_path.relative_to(paths.context_root)).replace("\\", "/"),
        ]
    )
    changelog_path.write_text("\n".join(body) + "\n", encoding="utf-8")
    return changelog_path, candidate_path


def cmd_save(args: argparse.Namespace) -> int:
    repo_root = _resolve_repo_root(_project_root_from_args(args))
    context_root = _resolve_context_root(repo_root, args.context_root)
    paths = TcPaths.for_repo(repo_root, context_root)
    _ensure_base_dirs(paths)

    intent_delta = (args.intent or "").strip()
    decisions = (args.decisions or "").strip()
    if not intent_delta or not decisions:
        print("error: session context is required (intent + decisions).", file=sys.stderr)
        return 2
    if intent_delta in {" ", "intent-delta"} or decisions in {" ", "decisions"}:
        print("error: placeholder semantic fields are not allowed.", file=sys.stderr)
        return 2

    user = _slugify(args.user or getpass.getuser())
    topic = args.topic.strip() if args.topic else _slugify(intent_delta)[:80]
    summary = args.summary.strip() if args.summary else f"Intent: {intent_delta}\n\nDecisions: {decisions}"
    day = date.today()

    changed_count: int | None = None
    if args.changes_source in {"uncommitted", "auto"}:
        diff = _git_uncommitted_diff(repo_root, context_root)
        if diff is not None:
            added, modified, deleted = diff
            changed_count = len(added) + len(modified) + len(deleted)

    changelog_path, candidate_path = _write_changelog(
        paths=paths,
        topic=topic,
        summary=summary,
        user=user,
        day=day,
        intent_delta=intent_delta,
        decisions=decisions,
        changed_count=changed_count,
    )
    print("Context save complete")
    print(f"- changelog: {changelog_path}")
    print(f"- candidate: {candidate_path}")
    return 0


def cmd_agent_run(args: argparse.Namespace) -> int:
    repo_root = _resolve_repo_root(_project_root_from_args(args))
    context_root = _resolve_context_root(repo_root, args.context_root)
    paths = TcPaths.for_repo(repo_root, context_root)
    _ensure_base_dirs(paths)

    intent = " ".join(args.intent).strip()
    intents_path = paths.agent_dir / "intents.json"
    if not intents_path.exists():
        print(f"error: missing intents file: {intents_path}", file=sys.stderr)
        return 2

    payload = json.loads(intents_path.read_text(encoding="utf-8"))
    rules = payload.get("rules", [])
    match = None
    for rule in rules:
        if isinstance(rule, dict) and rule.get("intent") == intent:
            match = rule
            break
    if not match:
        print(f"error: no mapped command for intent: {intent}", file=sys.stderr)
        return 2

    command = match.get("command")
    if not isinstance(command, list) or not command:
        print("error: invalid mapped command in intents.json", file=sys.stderr)
        return 2
    if command[0] != "tc":
        print(f"error: unsupported mapped executable: {command[0]}", file=sys.stderr)
        return 2

    command_to_run = list(command)
    if command_to_run[:3] == ["tc", "agent", "save"]:
        def _value(flag: str) -> str:
            if flag not in command_to_run:
                return ""
            idx = command_to_run.index(flag)
            return command_to_run[idx + 1].strip() if idx + 1 < len(command_to_run) else ""

        intent_val = _value("--intent")
        decisions_val = _value("--decisions")
        placeholder_like = (
            intent_val.startswith("<")
            or decisions_val.startswith("<")
            or intent_val in {"", "intent-delta", " "}
            or decisions_val in {"", "decisions", " "}
        )
        if placeholder_like:
            print("error: save intent received placeholder semantic fields.", file=sys.stderr)
            return 2

    return main(["--project-root", str(repo_root), "--context-root", str(context_root), *command_to_run[1:]])


def cmd_agent_save(args: argparse.Namespace) -> int:
    repo_root = _resolve_repo_root(_project_root_from_args(args))
    context_root = _resolve_context_root(repo_root, args.context_root)
    argv = [
        "--project-root",
        str(repo_root),
        "--context-root",
        str(context_root),
        "save",
        "--intent",
        args.intent,
        "--decisions",
        args.decisions,
        "--changes-source",
        args.changes_source,
    ]
    if args.topic:
        argv.extend(["--topic", args.topic])
    if args.summary:
        argv.extend(["--summary", args.summary])
    if args.user:
        argv.extend(["--user", args.user])
    return main(argv)


def cmd_status(args: argparse.Namespace) -> int:
    repo_root = _resolve_repo_root(_project_root_from_args(args))
    context_root = _resolve_context_root(repo_root, args.context_root)
    paths = TcPaths.for_repo(repo_root, context_root)
    _ensure_base_dirs(paths)
    shared_files = _collect_shared_files(paths.shared_dir)
    print("Shared context status")
    print(f"- repo_root: {repo_root}")
    print(f"- context_root: {context_root}")
    print(f"- shared files: {len(shared_files)}")
    print(f"- index file: {paths.index_dir / 'index.txt'}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="tc", description="Shared context CLI (embedded)")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    parser.add_argument("--project-root", help="Repository root (default: current directory)")
    parser.add_argument(
        "--context-root",
        help="Where to store context artifacts (default: .shared_context under repo root)",
    )

    sub = parser.add_subparsers(dest="command", required=True)

    p_init = sub.add_parser("init", help="Initialize context layout under context-root")
    p_init.add_argument("--project-root", dest="project_root_local", help="Repo root (default: current directory)")
    p_init.add_argument("--context-root", dest="context_root", help="Context root override (relative to repo root)")
    p_init.set_defaults(func=cmd_init)

    p_sync = sub.add_parser("sync", help="Refresh local sync state and index")
    p_sync.add_argument("--project-root", dest="project_root_local", help="Repo root (default: current directory)")
    p_sync.add_argument("--context-root", dest="context_root", help="Context root override")
    p_sync.add_argument("--json", action="store_true", help="Print machine-readable JSON output")
    p_sync.set_defaults(func=cmd_sync)

    p_save = sub.add_parser("save", help="Save semantic context and write changelog/candidate")
    p_save.add_argument("--project-root", dest="project_root_local", help="Repo root (default: current directory)")
    p_save.add_argument("--context-root", dest="context_root", help="Context root override")
    p_save.add_argument("--intent", help="User intent delta for this check-in")
    p_save.add_argument("--decisions", help="Decisions made in this check-in")
    p_save.add_argument("--topic", help="Optional topic override")
    p_save.add_argument("--summary", help="Optional summary override")
    p_save.add_argument("--user", help="Override author id")
    p_save.add_argument(
        "--changes-source",
        choices=["uncommitted", "auto"],
        default="auto",
        help="Change detection source (default: auto -> uncommitted if possible)",
    )
    p_save.set_defaults(func=cmd_save)

    p_status = sub.add_parser("status", help="Show shared context status")
    p_status.add_argument("--project-root", dest="project_root_local", help="Repo root (default: current directory)")
    p_status.add_argument("--context-root", dest="context_root", help="Context root override")
    p_status.set_defaults(func=cmd_status)

    p_agent = sub.add_parser("agent", help="Agent-oriented intent execution")
    agent_sub = p_agent.add_subparsers(dest="agent_command", required=True)

    p_agent_run = agent_sub.add_parser("run", help="Execute mapped command for an intent")
    p_agent_run.add_argument("--project-root", dest="project_root_local", help="Repo root (default: current directory)")
    p_agent_run.add_argument("--context-root", dest="context_root", help="Context root override")
    p_agent_run.add_argument("intent", nargs="+", help='Intent text, e.g. "sync latest context"')
    p_agent_run.set_defaults(func=cmd_agent_run)

    p_agent_save = agent_sub.add_parser("save", help="Structured save (requires semantic context)")
    p_agent_save.add_argument("--project-root", dest="project_root_local", help="Repo root (default: current directory)")
    p_agent_save.add_argument("--context-root", dest="context_root", help="Context root override")
    p_agent_save.add_argument("--intent", required=True, help="User intent delta for this check-in")
    p_agent_save.add_argument("--decisions", required=True, help="Decisions made in this check-in")
    p_agent_save.add_argument("--topic", help="Optional topic override")
    p_agent_save.add_argument("--summary", help="Optional summary override")
    p_agent_save.add_argument("--user", help="Override author id")
    p_agent_save.add_argument(
        "--changes-source",
        choices=["uncommitted", "auto"],
        default="auto",
        help="Change detection source (default: auto)",
    )
    p_agent_save.set_defaults(func=cmd_agent_save)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except TcError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
