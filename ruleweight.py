#!/usr/bin/env python3
"""RuleWeight — weigh the files your AI coding agent reads before your code.

Zero dependencies. Read-only. Python 3.10+.

The defaults are deliberately conservative and documented:
* Claude Code's memory docs recommend keeping CLAUDE.md under 200 lines and
  warn at 40,000 characters per file at a 200K context window.
* Codex commonly caps an AGENTS.md chain at 32 KiB. The repo-wide total is
  an upper bound for a single session, not an exact per-task measurement.
* Token counts are rough estimates (characters / 4), not billing advice.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable

__version__ = "0.1.0"

DEFAULT_CONTEXT_WINDOW = 200_000
DEFAULT_MAX_CLAUDE_LINES = 200
DEFAULT_MAX_CLAUDE_CHARS = 40_000
DEFAULT_AGENTS_BUDGET = 32_768
DEFAULT_DUPLICATE_MIN_CHARS = 600
DEFAULT_DUPLICATE_MIN_RATIO = 0.03
DUPLICATE_LINE_MIN_LENGTH = 40

IGNORED_DIRS = {
    ".git",
    ".hg",
    ".svn",
    "node_modules",
    "__pycache__",
    ".venv",
    "venv",
    "dist",
    "build",
    "coverage",
    ".next",
    ".nuxt",
    ".turbo",
    ".cache",
}
# Hidden directories that may contain real agent instructions.
ALLOWED_HIDDEN_DIRS = {".claude", ".cursor", ".windsurf", ".clinerules", ".github"}

CONTACT_URL = "https://github.com/SD9905/ruleweight/blob/main/CONTACT.md"
ISSUE_URL = "https://github.com/SD9905/ruleweight/issues/new?template=rule_review.yml"
DOC_CLAUDE = "https://code.claude.com/docs/en/memory"
DOC_CODEX = "https://github.com/openai/codex"


@dataclass
class RuleFile:
    path: str
    client: str
    lines: int
    chars: int
    bytes: int
    kind: str = "direct"
    imports: list[str] = field(default_factory=list)

    def as_dict(self) -> dict:
        return {
            "path": self.path,
            "client": self.client,
            "kind": self.kind,
            "lines": self.lines,
            "chars": self.chars,
            "bytes": self.bytes,
            "approx_tokens": math.ceil(self.chars / 4),
            "imports": self.imports,
        }


def classify(rel: Path) -> str | None:
    """Return a client label for a rule-file path, or None if it is not one."""
    low = [part.lower() for part in rel.parts]
    name = low[-1]

    if name in {"claude.md", "claude.local.md"}:
        return "Claude Code"
    if any(low[i] == ".claude" and i + 1 < len(low) and low[i + 1] == "rules" for i in range(len(low) - 1)):
        if name.endswith(".md"):
            return "Claude Code"

    if name == "agents.md":
        return "AGENTS.md"
    if name == "gemini.md":
        return "Gemini CLI"

    if name == ".cursorrules":
        return "Cursor"
    if any(low[i] == ".cursor" and i + 1 < len(low) and low[i + 1] == "rules" for i in range(len(low) - 1)):
        if name.endswith((".md", ".mdc")):
            return "Cursor"

    if name == ".windsurfrules":
        return "Windsurf"
    if any(low[i] == ".windsurf" and i + 1 < len(low) and low[i + 1] == "rules" for i in range(len(low) - 1)):
        if name.endswith(".md"):
            return "Windsurf"

    if name == ".clinerules" or ".clinerules" in low:
        return "Cline"

    if name == "copilot-instructions.md" or name.endswith(".instructions.md"):
        return "GitHub Copilot"

    return None


def _read_file(root: Path, path: Path, client: str, kind: str = "direct") -> RuleFile | None:
    try:
        if path.is_symlink():
            return None
        raw = path.read_bytes()
    except OSError:
        return None
    text = raw.decode("utf-8", errors="replace")
    rel = path.relative_to(root).as_posix()
    return RuleFile(
        path=rel,
        client=client,
        lines=len(text.splitlines()),
        chars=len(text),
        bytes=len(raw),
        kind=kind,
    )


def _import_candidates(text: str) -> Iterable[str]:
    """Yield @path tokens that look like local files.

    This is intentionally conservative: a candidate is used only if it resolves
    to an existing regular file inside the scanned repository.
    """
    pattern = re.compile(r"(?<![A-Za-z0-9._%+\-])@([A-Za-z0-9_./~\-]+)")
    for match in pattern.finditer(text):
        token = match.group(1).rstrip(".,;:!?)]}")
        if not token or token.startswith(("~/", "/")) or "://" in token:
            continue
        # Plain @handles are common in prose; require some path-like signal
        # unless the file itself exists (checked by the caller).
        yield token


def _normalise_excludes(exclude: Iterable[str]) -> tuple[str, ...]:
    return tuple(e.replace("\\", "/").strip("/") for e in exclude if e.replace("\\", "/").strip("/"))


def _is_excluded(rel: str, excludes: tuple[str, ...]) -> bool:
    return any(rel == prefix or rel.startswith(prefix + "/") for prefix in excludes)


def _expand_imports(root: Path, root_file: RuleFile, excludes: tuple[str, ...] = ()) -> dict[str, RuleFile]:
    """Follow local @path imports from a CLAUDE.md file, inside the repo only."""
    root_resolved = root.resolve()
    imports: dict[str, RuleFile] = {}
    seen: set[Path] = {root.resolve() / root_file.path}

    def visit(container: Path, depth: int = 0) -> None:
        if depth > 10:
            return
        try:
            text = container.read_bytes().decode("utf-8", errors="replace")
        except OSError:
            return
        for token in _import_candidates(text):
            target = (container.parent / token).resolve()
            try:
                target.relative_to(root_resolved)
            except ValueError:
                continue
            if target in seen or target.is_symlink() or not target.is_file():
                continue
            seen.add(target)
            rel = target.relative_to(root_resolved).as_posix()
            if _is_excluded(rel, excludes):
                continue
            item = _read_file(root_resolved, target, "CLAUDE.md import", kind="import")
            if item is not None:
                imports[item.path] = item
                visit(target, depth + 1)

    visit(root_resolved / root_file.path)
    return imports


def discover(root: Path, excludes: tuple[str, ...] = ()) -> dict[str, RuleFile]:
    """Find supported instruction files, ignoring dependency/build directories."""
    found: dict[str, RuleFile] = {}
    for dirpath, dirnames, filenames in os.walk(root):
        rel_dir = Path(dirpath).relative_to(root).as_posix()
        if rel_dir != "." and _is_excluded(rel_dir, excludes):
            dirnames[:] = []
            continue
        dirnames[:] = sorted(
            d for d in dirnames
            if d not in IGNORED_DIRS and (not d.startswith(".") or d in ALLOWED_HIDDEN_DIRS)
        )
        for filename in sorted(filenames):
            path = Path(dirpath) / filename
            rel = path.relative_to(root)
            if _is_excluded(rel.as_posix(), excludes):
                continue
            client = classify(rel)
            if client is None:
                continue
            item = _read_file(root, path, client)
            if item is not None:
                found[item.path] = item
    return found


def _norm_line(line: str) -> str:
    return re.sub(r"\s+", " ", line.strip().lstrip("-*•").strip()).lower()


def _find_duplicates_at(root: Path, files: dict[str, RuleFile]) -> tuple[int, list[dict]]:
    occurrences: dict[str, set[str]] = {}
    original: dict[str, str] = {}
    for rel in files:
        try:
            text = (root / rel).read_bytes().decode("utf-8", errors="replace")
        except OSError:
            continue
        for raw_line in text.splitlines():
            norm = _norm_line(raw_line)
            if len(norm) < DUPLICATE_LINE_MIN_LENGTH:
                continue
            occurrences.setdefault(norm, set()).add(rel)
            original.setdefault(norm, raw_line.strip())

    repeated = []
    duplicate_chars = 0
    for norm, paths in occurrences.items():
        if len(paths) < 2:
            continue
        count = len(paths)
        saved = len(norm) * (count - 1)
        duplicate_chars += saved
        repeated.append(
            {
                "text": original[norm][:140],
                "files": sorted(paths),
                "extra_chars": saved,
            }
        )
    repeated.sort(key=lambda item: (-item["extra_chars"], item["text"]))
    return duplicate_chars, repeated


def scan(
    root: Path | str = ".",
    *,
    context_window: int = DEFAULT_CONTEXT_WINDOW,
    max_lines: int = DEFAULT_MAX_CLAUDE_LINES,
    max_claude_chars: int = DEFAULT_MAX_CLAUDE_CHARS,
    agents_budget: int = DEFAULT_AGENTS_BUDGET,
    exclude: Iterable[str] = (),
) -> dict:
    """Scan a repository and return a JSON-serialisable result."""
    root = Path(root).resolve()
    excludes = _normalise_excludes(exclude)
    direct = discover(root, excludes)
    if not direct:
        return {
            "version": __version__,
            "root": ".",
            "summary": {
                "status": "nothing-to-weigh",
                "verdict": "No supported rule files found",
                "direct_files": 0,
                "imported_files": 0,
                "total_files": 0,
                "total_chars": 0,
                "approx_tokens": 0,
                "approx_context_percent": 0.0,
                "context_window": context_window,
                "agents_md_bytes": 0,
                "warnings": 0,
            },
            "files": [],
            "duplicates": [],
            "findings": [],
        }

    imported: dict[str, RuleFile] = {}
    for item in direct.values():
        if item.client == "Claude Code":
            expanded = _expand_imports(root, item, excludes)
            item.imports = sorted(expanded)
            for rel, imported_item in expanded.items():
                if rel not in direct and rel not in imported:
                    imported[rel] = imported_item
    all_files: dict[str, RuleFile] = {**direct, **imported}
    ordered = sorted(all_files.values(), key=lambda f: (-f.chars, f.path))

    total_chars = sum(f.chars for f in ordered)
    approx_tokens = math.ceil(total_chars / 4)
    percent = round((approx_tokens / context_window * 100) if context_window else 0.0, 2)
    agents_files = [f for f in direct.values() if f.client == "AGENTS.md"]
    agents_bytes = sum(f.bytes for f in agents_files)

    findings: list[dict] = []

    heavy_claude = [
        f for f in all_files.values()
        if f.client == "Claude Code" or f.kind == "import"
        if f.lines > max_lines or f.chars > max_claude_chars
    ]
    if heavy_claude:
        detail_bits = [f"{f.path}: {f.lines:,} lines, {f.chars:,} chars" for f in heavy_claude]
        findings.append(
            {
                "code": "claude-heavy",
                "severity": "warn",
                "title": "A Claude-loaded rule file is heavier than the published target",
                "detail": "; ".join(detail_bits)
                + f". Target: under {max_lines:,} lines per CLAUDE.md and under {max_claude_chars:,} chars per file at a 200K context window.",
                "paths": [f.path for f in heavy_claude],
                "reference": DOC_CLAUDE,
            }
        )

    if agents_bytes > agents_budget:
        findings.append(
            {
                "code": "agents-budget",
                "severity": "warn",
                "title": "AGENTS.md files exceed the common 32 KiB chain budget",
                "detail": f"{agents_bytes:,} bytes across {len(agents_files)} AGENTS.md file(s); budget {agents_budget:,} bytes. This repo-wide total is an upper bound for one session, not a per-task measurement.",
                "paths": [f.path for f in agents_files],
                "reference": DOC_CODEX,
            }
        )

    duplicate_chars, duplicates = _find_duplicates_at(root, all_files)
    duplicate_ratio = duplicate_chars / total_chars if total_chars else 0
    if duplicate_chars >= DEFAULT_DUPLICATE_MIN_CHARS and duplicate_ratio >= DEFAULT_DUPLICATE_MIN_RATIO:
        top = "; ".join(f'"{d["text"][:80]}" ({len(d["files"])} files)' for d in duplicates[:3])
        findings.append(
            {
                "code": "repeated-guidance",
                "severity": "warn",
                "title": "The same guidance is repeated across instruction files",
                "detail": f"{duplicate_chars:,} duplicated chars across {len(duplicates)} repeated line(s), about {duplicate_ratio * 100:.1f}% of the discovered rule text. Top repeats: {top}",
                "paths": sorted({p for d in duplicates for p in d["files"]}),
                "reference": "https://github.com/SD9905/ruleweight#what-to-trim-first",
            }
        )

    warnings = sum(1 for f in findings if f["severity"] == "warn")
    verdict = "Lean rules" if warnings == 0 else f"Needs a trim ({warnings} warning{'s' if warnings != 1 else ''})"
    status = "lean" if warnings == 0 else "attention"

    return {
        "version": __version__,
        "root": ".",
        "summary": {
            "status": status,
            "verdict": verdict,
            "direct_files": len(direct),
            "imported_files": len(imported),
            "total_files": len(ordered),
            "total_chars": total_chars,
            "approx_tokens": approx_tokens,
            "approx_context_percent": percent,
            "context_window": context_window,
            "agents_md_bytes": agents_bytes,
            "warnings": warnings,
        },
        "files": [f.as_dict() for f in ordered],
        "duplicates": duplicates[:20],
        "findings": findings,
    }


def render_text(result: dict) -> str:
    s = result["summary"]
    lines = [
        f"RuleWeight v{result['version']} · root: {result['root']}",
        "=" * 58,
    ]
    if s["total_files"] == 0:
        lines += [
            "No supported instruction files found.",
            "Supported: CLAUDE.md, AGENTS.md, GEMINI.md, Cursor rules, Windsurf rules,",
            "Cline rules, and GitHub Copilot instruction files.",
            "Nothing to weigh yet. Keep it lean when you add one.",
        ]
        return "\n".join(lines)

    lines += [
        f"Weight : {s['total_chars']:,} chars · ~{s['approx_tokens']:,} tokens (rough) · {s['approx_context_percent']:.2f}% of a {s['context_window']:,} window",
        f"Files  : {s['direct_files']} direct · {s['imported_files']} imported",
        f"Verdict: {s['verdict']}",
        "",
        "FILES (heaviest first)",
        f"  {'LINES':>7}  {'CHARS':>8}  {'CLIENT':<17}  PATH",
    ]
    for f in result["files"]:
        marker = " (import)" if f["kind"] == "import" else ""
        lines.append(f"  {f['lines']:>7,}  {f['chars']:>8,}  {f['client']:<17}  {f['path']}{marker}")

    if result["findings"]:
        lines += ["", "FINDINGS"]
        for finding in result["findings"]:
            lines += [
                f"[{finding['severity'].upper()}] {finding['code']} — {finding['title']}",
                f"       {finding['detail']}",
            ]
    else:
        lines += ["", "No overweight or repeated-rule warnings with the default checks."]

    lines += [
        "",
        "WHAT TO DO NEXT",
        "  • Move long examples and background into docs/ and reference them only when needed.",
        "  • Keep one canonical instruction file per directory or client; link instead of copying.",
        "  • Put task-specific procedures in an on-demand skill or workflow, not always-on rules.",
        "  • Re-run with --strict in CI to stop the rules from quietly growing again.",
        "",
        "Rough token estimate: chars / 4. Actual tokenization varies by model and language.",
        f"Free rule review → {ISSUE_URL}",
        f"All contact routes → {CONTACT_URL}",
    ]
    return "\n".join(lines)


def render_markdown(result: dict) -> str:
    s = result["summary"]
    lines = ["# RuleWeight report", ""]
    if s["total_files"] == 0:
        lines += ["No supported instruction files were found.", ""]
        return "\n".join(lines)
    lines += [
        f"**Verdict:** {s['verdict']}  ",
        f"**Weight:** {s['total_chars']:,} chars · ~{s['approx_tokens']:,} tokens (chars / 4, rough) · {s['approx_context_percent']:.2f}% of a {s['context_window']:,} window  ",
        f"**Files:** {s['direct_files']} direct + {s['imported_files']} imported",
        "",
        "## Files",
        "",
        "| Lines | Chars | Client | Path |",
        "|---:|---:|---|---|",
    ]
    for f in result["files"]:
        marker = " (import)" if f["kind"] == "import" else ""
        lines.append(f"| {f['lines']:,} | {f['chars']:,} | {f['client']} | `{f['path']}`{marker} |")
    lines += ["", "## Findings", ""]
    if result["findings"]:
        for finding in result["findings"]:
            lines += [f"### {finding['severity'].upper()}: {finding['title']}", "", finding["detail"], ""]
    else:
        lines += ["No warnings with the default checks.", ""]
    lines += [
        "## What to do next",
        "",
        "- Move long examples and background into docs/ and reference them only when needed.",
        "- Keep one canonical instruction file per directory or client; link instead of copying.",
        "- Put task-specific procedures in an on-demand skill or workflow, not always-on rules.",
        "- Re-run with `--strict` in CI to keep the rule set from growing back.",
        "",
        "_Token counts are rough estimates, not billing advice._",
    ]
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="ruleweight",
        description="Weigh the instruction files your AI coding agent reads before your code.",
    )
    parser.add_argument("root", nargs="?", default=".", help="repository to scan (default: .)")
    parser.add_argument("--json", action="store_true", help="emit JSON")
    parser.add_argument("--markdown", action="store_true", help="emit a Markdown report")
    parser.add_argument("--strict", action="store_true", help="exit 1 when there are warnings")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    parser.add_argument("--context-window", type=int, default=DEFAULT_CONTEXT_WINDOW,
                        help="context window used for the rough percentage (default: 200000)")
    parser.add_argument("--max-lines", type=int, default=DEFAULT_MAX_CLAUDE_LINES,
                        help="line target for Claude-loaded files (default: 200)")
    parser.add_argument("--max-claude-chars", type=int, default=DEFAULT_MAX_CLAUDE_CHARS,
                        help="per-file character warning threshold for Claude-loaded files (default: 40000)")
    parser.add_argument("--agents-budget", type=int, default=DEFAULT_AGENTS_BUDGET,
                        help="AGENTS.md repo-total byte budget (default: 32768)")
    parser.add_argument("--exclude", action="append", default=[], metavar="PATH",
                        help="skip a relative path prefix (repeatable), e.g. --exclude examples")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.json and args.markdown:
        parser.error("use only one of --json and --markdown")
    root = Path(args.root)
    if not root.exists():
        parser.error(f"path does not exist: {args.root}")
    if not root.is_dir():
        parser.error(f"path is not a directory: {args.root}")
    if args.context_window <= 0 or args.max_lines <= 0 or args.max_claude_chars <= 0 or args.agents_budget <= 0:
        parser.error("numeric thresholds must be positive")

    result = scan(
        root,
        context_window=args.context_window,
        max_lines=args.max_lines,
        max_claude_chars=args.max_claude_chars,
        agents_budget=args.agents_budget,
        exclude=args.exclude,
    )

    if args.json:
        print(json.dumps(result, indent=2, ensure_ascii=False))
    elif args.markdown:
        print(render_markdown(result))
    else:
        print(render_text(result))

    return 1 if args.strict and result["summary"]["warnings"] > 0 else 0


if __name__ == "__main__":
    raise SystemExit(main())
