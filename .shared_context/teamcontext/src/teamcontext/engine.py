from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class EngineResult:
    ok: bool
    message: str


class FallbackEngine:
    """Minimal local index writer (no OpenViking dependency)."""

    def health(self) -> EngineResult:
        return EngineResult(True, "fallback engine (no OpenViking)")

    def index_shared_docs(self, shared_files: list[Path], root: Path, index_file: Path) -> EngineResult:
        lines: list[str] = ["# Shared Context Index", ""]
        lines.append("- engine=fallback")
        for p in shared_files:
            rel = p.relative_to(root)
            stat = p.stat()
            lines.append(f"- {rel} | mtime={int(stat.st_mtime)} | bytes={stat.st_size}")

        index_file.parent.mkdir(parents=True, exist_ok=True)
        index_file.write_text("\n".join(lines) + "\n", encoding="utf-8")
        return EngineResult(True, f"wrote {index_file}")
